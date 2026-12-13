#!/usr/bin/env python3
"""Extract WeChat 4.x database keys from the running Weixin.exe process.

Primary route: TANGandXUE/wcdb-key-tool (runtime Config.Cipher scan).
Fallback (if it finds nothing): see references/keys.md (Frida spawn + PBKDF2).
"""
import argparse
import json
import os
import subprocess
import sys

REPO = "https://github.com/TANGandXUE/wcdb-key-tool.git"
TOOL_SCRIPT = "wcdb_key_tool_windows.py"


def ensure_tool(tool_dir):
    if os.path.isdir(os.path.join(tool_dir, ".git")):
        return tool_dir
    parent = os.path.dirname(tool_dir)
    os.makedirs(parent, exist_ok=True)
    print("[*] cloning wcdb-key-tool ->", tool_dir)
    r = subprocess.run(["git", "clone", "--depth", "1", REPO, tool_dir],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:], r.stderr[-2000:])
        sys.exit("clone failed; clone manually into " + tool_dir)
    return tool_dir


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db-dir", required=True, help="<account>/db_storage")
    ap.add_argument("--out", default="keys.json")
    ap.add_argument("--tool-dir", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "wcdb-key-tool"))
    args = ap.parse_args()

    db_dir = os.path.abspath(args.db_dir)
    if not os.path.isdir(db_dir):
        sys.exit("db-dir not found: " + db_dir)

    tool = ensure_tool(args.tool_dir)
    cmd = [sys.executable, os.path.join(tool, TOOL_SCRIPT), "extract",
           "--db-dir", db_dir, "--output", os.path.abspath(args.out)]
    print("[*] running:", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(r.stdout[-4000:])
    if r.returncode != 0:
        print(r.stderr[-4000:])

    out = os.path.abspath(args.out)
    if not os.path.exists(out):
        sys.exit("no keys file produced. Fall back to references/keys.md (Frida route).")
    data = json.load(open(out, encoding="utf-8"))
    dbs = {k: v for k, v in data.items() if isinstance(v, dict) and "enc_key" in v}
    print("[+] keys:", len(dbs), "databases ->", out)
    if not dbs:
        print("[!] 0 keys. Try: close/reopen WeChat, or use references/keys.md fallback.")


if __name__ == "__main__":
    main()
