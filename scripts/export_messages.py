#!/usr/bin/env python3
"""Export one WeChat 4.x conversation from decrypted DBs to jsonl + Markdown."""
import argparse
import datetime
import hashlib
import html
import json
import os
import re
import sqlite3

import zstandard as zstd

MSG_DBS = ["message\\message_0.db", "message\\message_1.db", "message\\message_2.db",
           "message\\message_3.db", "message\\message_4.db"]


def ro(path):
    return sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True)


def maybe_zstd(v, ct):
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if v[:4] == b"\x28\xb5\x2f\xfd" or ct == 4:
        try:
            return zstd.ZstdDecompressor().decompress(v, max_output_size=8 * 1024 * 1024).decode("utf-8", "replace")
        except Exception:
            return "<zstd decode fail>"
    return v.decode("utf-8", "replace")


def get_tag(s, tag):
    m = re.search(r"<%s>(.*?)</%s>" % (tag, tag), s or "", re.S)
    if not m:
        return ""
    v = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1), flags=re.S)
    return html.unescape(v).strip()


def render(m, self_wxid, other):
    bt = m["local_type"] & 0xFFFFFFFF
    c = maybe_zstd(m["content"], m.get("ct_content", 0))
    if bt == 1:
        return c.strip()
    if bt == 3:
        return "[图片]"
    if bt == 34:
        return "[语音]"
    if bt == 43:
        return "[视频]"
    if bt == 47:
        return "[表情]"
    if bt == 49:
        title = get_tag(c, "title")
        t = get_tag(c, "type")
        label = {"57": "引用回复", "6": "文件", "19": "聊天记录", "5": "链接"}.get(t, "App消息")
        parts = ["[%s] %s" % (label, title)] if title else ["[%s]" % label]
        ref = re.search(r"<refermsg>(.*?)</refermsg>", c, re.S)
        if ref:
            rc = get_tag(ref.group(1), "content")
            rdisp = get_tag(ref.group(1), "displayname")
            rs = rc[:300] if rc else ""
            if rs:
                parts.append("（引用 %s：%s）" % (rdisp, rs))
        return " ".join(parts)
    if bt == 10000:
        return "[系统] " + (get_tag(c, "content") or c[:200])
    if bt == 50:
        return "[语音通话]"
    return "[type=%d] %s" % (m["local_type"], c[:200])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--decrypted", required=True, help="dir produced by decrypt_databases.py")
    ap.add_argument("--wxid", required=True, help="contact wxid")
    ap.add_argument("--name", required=True, help="display name used in output")
    ap.add_argument("--out", required=True, help="output dir")
    ap.add_argument("--self-wxid", default="", help="your own wxid (for 我/对方 labels); inferred if omitted")
    ap.add_argument("--since", default="")
    ap.add_argument("--until", default="")
    args = ap.parse_args()

    dec = os.path.abspath(args.decrypted)
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    self_wxid = args.self_wxid
    if not self_wxid:
        # decrypted dirs usually live next to <wxid>_xxxx; try the parent chain
        for part in reversed(dec.split(os.sep)):
            m = re.match(r"(wxid_[0-9a-zA-Z]+)_", part)
            if m:
                self_wxid = m.group(1)
                break
    tbl = "Msg_" + hashlib.md5(args.wxid.encode()).hexdigest()
    print("[*] table:", tbl, "| self:", self_wxid or "(unknown)")

    rows = []
    for rel in MSG_DBS:
        p = os.path.join(dec, rel)
        if not os.path.exists(p):
            continue
        c = ro(p)
        try:
            has = c.execute("select count(*) from sqlite_master where type='table' and name=?", (tbl,)).fetchone()[0]
            if not has:
                c.close()
                continue
            n2 = {rid: name for rid, name in c.execute("select rowid,user_name from Name2Id")}
            cur = c.execute("""select local_id,local_type,real_sender_id,create_time,
                                      message_content,source,WCDB_CT_message_content,WCDB_CT_source
                               from %s order by create_time""" % tbl)
            for lid, lt, rsid, ct, content, source, ctc, cts in cur:
                rows.append({
                    "db": rel, "local_id": lid, "local_type": lt,
                    "create_time": ct,
                    "dt": datetime.datetime.fromtimestamp(ct).strftime("%Y-%m-%d %H:%M:%S"),
                    "sender": n2.get(rsid, ""),
                    "content": maybe_zstd(content, ctc),
                    "ct_content": ctc,
                    "source": maybe_zstd(source, cts),
                })
        finally:
            c.close()

    rows.sort(key=lambda r: r["create_time"])
    if args.since:
        rows = [r for r in rows if r["dt"] >= args.since]
    if args.until:
        rows = [r for r in rows if r["dt"] <= args.until]
    print("[+] messages:", len(rows), "| range:",
          rows[0]["dt"] if rows else "-", "..", rows[-1]["dt"] if rows else "-")

    with open(os.path.join(out, args.name + ".jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    lines = ["# 与%s的聊天记录（%d 条）\n" % (args.name, len(rows)),
             "- 时间范围：%s ~ %s\n" % (rows[0]["dt"] if rows else "-", rows[-1]["dt"] if rows else "-")]
    cur = None
    for r in rows:
        d = r["dt"][:10]
        if d != cur:
            cur = d
            lines.append("\n## %s\n" % d)
        who = "我" if self_wxid and r["sender"] == self_wxid else args.name
        txt = render(r, self_wxid, args.name).replace("\n", "\n  ")
        lines.append("- **%s %s**：%s" % (r["dt"][11:16], who, txt))
    open(os.path.join(out, args.name + ".md"), "w", encoding="utf-8").write("\n".join(lines))
    print("[+] wrote", os.path.join(out, args.name + ".md"))


if __name__ == "__main__":
    main()
