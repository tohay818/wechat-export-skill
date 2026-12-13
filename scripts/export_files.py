#!/usr/bin/env python3
"""Export plain (unencrypted) chat attachment files from <account>/msg/file/<YYYY-MM>/."""
import argparse
import os
import shutil


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--account-dir", required=True, help="<xwechat_files>/<wxid>_xxxx")
    ap.add_argument("--out", required=True)
    ap.add_argument("--since", default="", help="first month, e.g. 2026-08")
    ap.add_argument("--keywords", default="", help="comma-separated filename filters")
    ap.add_argument("--copy", action="store_true", help="copy files (default: only list)")
    args = ap.parse_args()

    root = os.path.join(os.path.abspath(args.account_dir), "msg", "file")
    if not os.path.isdir(root):
        raise SystemExit("not found: " + root + " (this account may have no files)")
    kws = [k.strip().lower() for k in args.keywords.split(",") if k.strip()]
    out = os.path.abspath(args.out)
    n = 0
    for month in sorted(os.listdir(root)):
        if args.since and month < args.since:
            continue
        md = os.path.join(root, month)
        if not os.path.isdir(md):
            continue
        for r, _, files in os.walk(md):
            for f in files:
                low = f.lower()
                if kws and not any(k in low for k in kws):
                    continue
                src = os.path.join(r, f)
                size = os.path.getsize(src)
                print("%s  %8.1fKB  %s" % (month, size / 1024, f))
                n += 1
                if args.copy:
                    os.makedirs(os.path.join(out, month), exist_ok=True)
                    shutil.copy2(src, os.path.join(out, month, f))
    print("[+] %d files%s" % (n, " copied to " + out if args.copy else ""))


if __name__ == "__main__":
    main()
