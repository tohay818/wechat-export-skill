#!/usr/bin/env python3
"""Parallel OCR for exported chat images (RapidOCR, downscale to <=1280 px)."""
import argparse
import glob
import multiprocessing as mp
import os

_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _engine = RapidOCR()
    return _engine


def work(args):
    src, dst, max_side = args
    try:
        from PIL import Image
        im = Image.open(src)
        im.load()
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side), Image.LANCZOS)
        if im.mode != "RGB":
            im = im.convert("RGB")
        tmp = dst + ".jpg"
        im.save(tmp, "JPEG", quality=88)
        try:
            res, _ = _get_engine()(tmp)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        text = "\n".join(r[1] for r in res) if res else ""
    except Exception as e:
        text = ""
    open(dst, "w", encoding="utf-8").write(text)
    return src, len(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-side", type=int, default=1280)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    files = sorted(glob.glob(os.path.join(args.images, "**", "*.png"), recursive=True) +
                   glob.glob(os.path.join(args.images, "**", "*.jpg"), recursive=True))
    tasks = []
    for f in files:
        dst = os.path.join(args.out, os.path.basename(f) + ".txt")
        if os.path.exists(dst) and os.path.getsize(dst) > 0:
            continue
        tasks.append((f, dst, args.max_side))
    print("[*] images:", len(files), "| to OCR:", len(tasks))
    if not tasks:
        return
    with mp.Pool(args.workers) as pool:
        for i, (src, n) in enumerate(pool.imap_unordered(work, tasks)):
            if i % 10 == 0:
                print("  %d/%d %s (%d chars)" % (i, len(tasks), os.path.basename(src), n), flush=True)
    print("[+] done ->", args.out)


if __name__ == "__main__":
    main()
