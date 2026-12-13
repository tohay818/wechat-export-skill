#!/usr/bin/env python3
"""Keyword search over exported message JSONL with context."""
import argparse
import json
import re


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--jsonl", required=True, nargs="+")
    ap.add_argument("--kw", required=True, help="comma-separated keywords (case-insensitive)")
    ap.add_argument("--context", type=int, default=2)
    ap.add_argument("--max-hits", type=int, default=200)
    args = ap.parse_args()

    kws = [k.strip().lower() for k in args.kw.split(",") if k.strip()]
    pat = re.compile("|".join(re.escape(k) for k in kws), re.I)
    hits = 0
    for path in args.jsonl:
        try:
            rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        except Exception as e:
            print("skip", path, e)
            continue
        print("\n== %s (%d msgs)" % (path, len(rows)))
        idx = [i for i, r in enumerate(rows) if pat.search(r.get("content") or "") or pat.search(r.get("source") or "")]
        shown = set()
        for i in idx:
            if hits >= args.max_hits:
                return
            print("  --- hit", rows[i].get("dt", ""))
            for j in range(max(0, i - args.context), min(len(rows), i + args.context + 1)):
                if j in shown:
                    continue
                shown.add(j)
                r = rows[j]
                who = "我" if r.get("sender", "").startswith("wxid_") and j == i and r.get("sender") == r.get("_self") else r.get("sender", "")
                txt = (r.get("content") or "")[:300].replace("\n", " ")
                print("  %s | %s" % (r.get("dt", ""), txt))
            hits += 1
    print("\n[+] hits:", hits)


if __name__ == "__main__":
    main()
