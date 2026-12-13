#!/usr/bin/env python3
"""Match chat image messages to .dat files and decrypt them (V2 format, per-file XOR key)."""
import argparse
import collections
import hashlib
import json
import os
import sqlite3
import struct
import subprocess
import tempfile

import numpy as np

import v2dec

TYPE2KIND = {0x40001: "t", 0x10001: "h", 0x20001: "orig"}


def ro(path):
    return sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True)


def collect_images(decrypted, chats=None):
    db = os.path.join(decrypted, "message", "message_resource.db")
    if not os.path.exists(db):
        raise SystemExit("missing " + db + " (run decrypt_databases.py first)")
    c = ro(db)
    rowid2name = {r[0]: r[1] for r in c.execute("select rowid,user_name from ChatName2Id")}
    wanted = None
    if chats:
        wanted = set()
        for pair in chats.split(","):
            if "=" in pair:
                wanted.add(pair.split("=", 1)[0].strip())
            elif pair.strip():
                wanted.add(pair.strip())
    res = collections.defaultdict(dict)
    for chat_id, ct, lid, lt, typ, size in c.execute("""
            select i.chat_id, i.message_create_time, i.message_local_id,
                   i.message_local_type, d.type, d.size
            from MessageResourceInfo i
            join MessageResourceDetail d on d.message_id = i.message_id"""):
        if (lt & 0xFFFFFFFF) != 3:
            continue
        name = rowid2name.get(chat_id)
        if not name or (wanted and name not in wanted):
            continue
        kind = TYPE2KIND.get(typ)
        if kind:
            res[(name, ct, lid)][kind] = size
    c.close()
    return res


def attach_groups(account_dir, chat_wxid):
    d = os.path.join(account_dir, "msg", "attach", hashlib.md5(chat_wxid.encode()).hexdigest())
    g = collections.defaultdict(dict)
    if not os.path.isdir(d):
        return g
    for root, _, files in os.walk(d):
        for f in files:
            if not f.endswith(".dat"):
                continue
            stem, kind = f[:-4], "orig"
            for suf, k in (("_t", "t"), ("_h", "h")):
                if stem.endswith(suf):
                    stem, kind = stem[:-2], k
                    break
            p = os.path.join(root, f)
            g[stem][kind] = {"path": p, "size": os.path.getsize(p)}
    return g


def score(msg, group):
    common = [k for k in msg if k in group]
    if not common:
        return 0
    for k in common:
        if msg[k] != group[k]["size"]:
            return 0
    s = 10 * len(common)
    for k, w in (("orig", 40), ("h", 30), ("t", 5)):
        if k in common:
            s += w
    return s


def hevc_fallback(dat_path, aes_key, dst_base):
    """Try candidate keys, decode to PNG via ffmpeg, pick the non-blank frame."""
    data = open(dat_path, "rb").read()
    parts = v2dec._split(data, aes_key)
    if not parts:
        return None
    dec, raw, xored = parts
    if v2dec.detect(dec[:16]) != "hevc":
        return None
    ff = os.environ.get("FFMPEG") or shutil_which("ffmpeg")
    if not ff:
        return None
    for key_list in ([0x88, 0x37, 0x11, 0xBF], list(range(256))):
        found = False
        for k in key_list:
            full = dec + raw + bytes(b ^ k for b in xored)
            pos = -1
            for sig in (b"\x00\x00\x00\x01", b"\x00\x00\x01"):
                pos = full.find(sig, 8)
                if pos >= 0:
                    break
            if pos < 0:
                continue
            dst = dst_base + ".png"
            ok = _ffmpeg_hevc(ff, full[pos:], dst)
            if ok:
                try:
                    from PIL import Image
                    im = Image.open(dst)
                    im.load()
                    arr = np.asarray(im.convert("L"), dtype="float32")
                    if arr.std() > 5:
                        return dst
                    found = True
                except Exception:
                    pass
        if not found:
            continue  # shortcut list failed; fall through to brute force
    return None


def _ffmpeg_hevc(ff, data, dst):
    h = dst + ".hevc"
    open(h, "wb").write(data)
    try:
        r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", h, "-frames:v", "1", dst],
                           capture_output=True, timeout=120)
        return r.returncode == 0 and os.path.exists(dst)
    finally:
        try:
            os.unlink(h)
        except OSError:
            pass


def shutil_which(x):
    import shutil
    return shutil.which(x)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--account-dir", required=True, help="<xwechat_files>/<wxid>_xxxx")
    ap.add_argument("--decrypted", required=True, help="decrypted dir (for message_resource.db)")
    ap.add_argument("--aes-key", required=True, help="16-byte image AES key from Weixin memory")
    ap.add_argument("--out", required=True)
    ap.add_argument("--chats", default="", help='optional "wxid=Name,wxid2=Name2" filter')
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    aes_key = args.aes_key.encode("ascii")[:16]
    account = os.path.abspath(args.account_dir)
    dec = os.path.abspath(args.decrypted)
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    images = collect_images(dec, args.chats or None)
    print("[*] image messages:", len(images))

    # cache attach groups per chat wxid
    groups = {}
    for (chat, ct, lid) in images:
        if chat not in groups:
            groups[chat] = attach_groups(account, chat)
    print("[*] chats with attach dirs:", [(c, len(g)) for c, g in groups.items() if g])

    mapping = []
    ok = fail = 0
    for i, ((chat, ct, lid), msg) in enumerate(sorted(images.items())):
        if args.limit and i >= args.limit:
            break
        g = groups.get(chat) or {}
        best, bscore = None, 0
        for stem, grp in g.items():
            sc = score(msg, grp)
            if sc > bscore:
                best, bscore = stem, sc
        if not best or bscore < 50:
            fail += 1
            continue
        grp = g[best]
        done = None
        for kind in ("h", "t", "orig"):
            if kind not in grp:
                continue
            im, fmt = v2dec.decode_v2(grp[kind]["path"], aes_key)
            if im is not None:
                done = v2dec.save_image(im, fmt, os.path.join(out, chat, "%s_%s_%s_%s" % (ct, chat, best[:8], kind)))
                if done:
                    break
        if not done and "orig" in grp:
            done = hevc_fallback(grp["orig"]["path"], aes_key,
                                 os.path.join(out, chat, "%s_%s_%s_orig" % (ct, chat, best[:8])))
        if done:
            ok += 1
            mapping.append({"chat": chat, "create_time": ct, "local_id": lid, "stem": best, "file": done})
        else:
            fail += 1
    json.dump(mapping, open(os.path.join(out, "image_mapping.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("[+] decoded %d, failed %d -> %s" % (ok, fail, out))


if __name__ == "__main__":
    main()
