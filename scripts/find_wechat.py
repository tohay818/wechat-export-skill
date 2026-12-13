#!/usr/bin/env python3
"""Locate WeChat/Weixin data directories on Windows."""
import argparse
import os
import sys
import time


def candidates():
    home = os.path.expanduser("~")
    docs = os.path.join(home, "Documents")
    out = [
        os.path.join(docs, "xwechat_files"),
        os.path.join(docs, "WeChat Files"),
        os.path.join(home, "xwechat_files"),
    ]
    for drive in ("C:", "D:", "E:"):
        out.append(os.path.join(drive + os.sep, "xwechat_files"))
        out.append(os.path.join(drive + os.sep, "WeChat Files"))
    return [p for p in out if os.path.isdir(p)]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", help="explicit xwechat_files root to inspect")
    args = ap.parse_args()

    roots = [args.root] if args.root else candidates()
    if not roots:
        print("No WeChat data root found. Check 微信 -> 设置 -> 文件管理 for the data directory.")
        sys.exit(1)

    for root in roots:
        print("\n== root:", root)
        for name in sorted(os.listdir(root)):
            p = os.path.join(root, name)
            if not os.path.isdir(p):
                continue
            dbd = os.path.join(p, "db_storage")
            if os.path.isdir(dbd):
                msg = os.path.join(dbd, "message")
                newest = 0
                newest_name = ""
                if os.path.isdir(msg):
                    import re
                    for f in os.listdir(msg):
                        if re.match(r"^message_\d+\.db$", f):
                            mt = os.path.getmtime(os.path.join(msg, f))
                            if mt > newest:
                                newest, newest_name = mt, f
                print("  account:", name)
                print("    db_storage:", dbd)
                if newest:
                    print("    newest DB:", newest_name, "mtime:", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(newest)))
                # quick activity hint
                print("    (active account = newest DB mtime; WeChat must be running to extract keys)")
            elif os.path.isdir(os.path.join(p, "Msg")):
                print("  LEGACY 3.x account:", name, "(not supported by this skill's scripts)")


if __name__ == "__main__":
    main()
