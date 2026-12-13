#!/usr/bin/env python3
"""Decrypt WeChat 4.x SQLCipher4 databases (AES-256-CBC, page 4096, reserve 80) + patch WAL."""
import argparse
import json
import os
import shutil
import sqlite3
import struct

from Crypto.Cipher import AES

PAGE = 4096
RESERVE = 80
SALT = 16
IV = 16
SQLITE_HDR = b"SQLite format 3\x00"


def ro_conn(path):
    return sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True)


def copy_shared(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(src, "rb") as f, open(dst, "wb") as g:
        shutil.copyfileobj(f, g)


def decrypt_page(key, page, pgno):
    iv = page[PAGE - RESERVE:PAGE - RESERVE + IV]
    if pgno == 1:
        enc = page[SALT:PAGE - RESERVE]
        dec = AES.new(key, AES.MODE_CBC, iv).decrypt(enc)
        return SQLITE_HDR + dec + b"\x00" * RESERVE
    enc = page[:PAGE - RESERVE]
    dec = AES.new(key, AES.MODE_CBC, iv).decrypt(enc)
    return dec + b"\x00" * RESERVE


def decrypt_file(src, dst, key):
    size = os.path.getsize(src)
    pages = size // PAGE + (1 if size % PAGE else 0)
    with open(src, "rb") as f, open(dst, "wb") as g:
        for pgno in range(1, pages + 1):
            page = f.read(PAGE)
            if not page:
                break
            if len(page) < PAGE:
                page += b"\x00" * (PAGE - len(page))
            g.write(decrypt_page(key, page, pgno))
    return pages


def patch_wal(wal_path, db_path, key):
    if not os.path.exists(wal_path):
        return 0
    wsize = os.path.getsize(wal_path)
    if wsize <= 32:
        return 0
    frame = 24 + PAGE
    patched = 0
    with open(wal_path, "rb") as wf, open(db_path, "r+b") as df:
        hdr = wf.read(32)
        s1 = struct.unpack(">I", hdr[16:20])[0]
        s2 = struct.unpack(">I", hdr[20:24])[0]
        while wf.tell() + frame <= wsize:
            fh = wf.read(24)
            if len(fh) < 24:
                break
            pgno = struct.unpack(">I", fh[0:4])[0]
            f1 = struct.unpack(">I", fh[8:12])[0]
            f2 = struct.unpack(">I", fh[12:16])[0]
            ep = wf.read(PAGE)
            if len(ep) < PAGE:
                break
            if pgno == 0 or pgno > 2_000_000 or f1 != s1 or f2 != s2:
                continue
            df.seek((pgno - 1) * PAGE)
            df.write(decrypt_page(key, ep, pgno))
            patched += 1
    return patched


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db-dir", required=True, help="<account>/db_storage")
    ap.add_argument("--keys", required=True, help="keys.json produced by extract_keys.py")
    ap.add_argument("--out", required=True)
    ap.add_argument("--snapshot", default=None, help="copy live DB/WAL here before decrypting (default: <out>/../snapshot)")
    args = ap.parse_args()

    db_dir = os.path.abspath(args.db_dir)
    out = os.path.abspath(args.out)
    snap = os.path.abspath(args.snapshot) if args.snapshot else os.path.join(os.path.dirname(out), "snapshot")
    os.makedirs(out, exist_ok=True)
    os.makedirs(snap, exist_ok=True)

    keys = json.load(open(args.keys, encoding="utf-8"))
    dbs = {k: v for k, v in keys.items() if isinstance(v, dict) and "enc_key" in v}
    print("[*] keys:", len(dbs), "| out:", out)

    ok = 0
    for rel, info in sorted(dbs.items()):
        src = os.path.join(db_dir, rel.replace("\\", os.sep))
        if not os.path.exists(src):
            print("  MISS", rel)
            continue
        sdb = os.path.join(snap, rel)
        copy_shared(src, sdb)
        if os.path.exists(src + "-wal"):
            copy_shared(src + "-wal", sdb + "-wal")
        dst = os.path.join(out, rel)
        pages = decrypt_file(sdb, dst, bytes.fromhex(info["enc_key"]))
        frames = patch_wal(sdb + "-wal", dst, bytes.fromhex(info["enc_key"]))
        try:
            c = ro_conn(dst)
            n = c.execute("select count(*) from sqlite_master where type='table'").fetchone()[0]
            c.close()
            status = "OK tables=%d" % n
            ok += 1
        except Exception as e:
            status = "SQLITE FAIL %s" % e
        print("  %-46s pages=%-6d wal=%-4d %s" % (rel, pages, frames, status))
    print("[+] decrypted %d/%d" % (ok, len(dbs)))


if __name__ == "__main__":
    main()
