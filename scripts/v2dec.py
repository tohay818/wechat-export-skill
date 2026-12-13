#!/usr/bin/env python3
"""WeChat 4.x image .dat decoder (V2: AES-128-ECB + per-file XOR tail; V1/legacy supported).

Adapted from the WeChat image format description in 328336690/wechat-decrypt (MIT) and
extended with per-file XOR-key derivation and brute-force validation.
"""
import os
import shutil
import struct
import subprocess
import tempfile

from Crypto.Cipher import AES
from Crypto.Util import Padding
from PIL import Image

MAGICS = [(b"\xff\xd8\xff", "jpg"), (b"\x89PNG", "png"), (b"GIF8", "gif"),
          (b"RIFF", "webp"), (b"wxgf", "hevc"), (b"BM", "bmp")]
ENDS = {"jpg": b"\xff\xd9", "png": b"\x49\x45\x4e\x44\xae\x42\x60\x82", "gif": b"\x3b"}
V1_KEY = b"cfcd208495d565ef"


def detect(head):
    for m, n in MAGICS:
        if head.startswith(m):
            return n
    return "bin"


def _split(data, aes_key):
    sig = data[:6]
    if sig == b"\x07\x08V1\x08\x07":
        aes_key = V1_KEY
    aes_size, xor_size = struct.unpack_from("<LL", data, 6)
    aligned = aes_size - (~(~aes_size % 16))
    if 15 + aligned > len(data):
        return None
    try:
        dec = Padding.unpad(AES.new(aes_key, AES.MODE_ECB).decrypt(data[15:15 + aligned]), 16)
    except Exception:
        return None
    tail = data[15 + aligned:]
    raw_len = len(tail) - xor_size
    if raw_len < 0:
        return None
    return dec, tail[:raw_len], tail[raw_len:]


def _assemble(dec, raw, xored, key):
    return dec + raw + bytes(b ^ key for b in xored)


def _loads(data):
    tmp = tempfile.NamedTemporaryFile(suffix=".bin", delete=False)
    tmp.write(data)
    tmp.close()
    try:
        im = Image.open(tmp.name)
        im.load()
        return im
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def decode_v2(path, aes_key):
    data = open(path, "rb").read()
    parts = _split(data, aes_key)
    if not parts:
        return None, None
    dec, raw, xored = parts
    fmt = detect(dec[:16])

    # derive XOR key from the expected file ending
    keys = []
    if fmt in ENDS and xored:
        exp = ENDS[fmt]
        k = xored[-1] ^ exp[-1]
        if len(xored) >= len(exp) and all((xored[len(xored) - len(exp) + i] ^ k) == exp[i] for i in range(len(exp))):
            keys.append(k)
    for k in (0x88, 0x37, 0x11, 0xBF):
        if k not in keys:
            keys.append(k)

    for k in keys:
        full = _assemble(dec, raw, xored, k)
        try:
            im = _loads(full)
            return im, fmt
        except Exception:
            continue

    # brute force all 256 XOR keys, validate by full image decode + pixel variance
    best = None
    for k in range(256):
        full = _assemble(dec, raw, xored, k)
        try:
            im = _loads(full)
            if im.width * im.height <= 0:
                continue
            import numpy as np
            arr = np.asarray(im.convert("L"), dtype="float32")
            score = float(arr.std())
        except Exception:
            continue
        if best is None or score > best[0]:
            best = (score, full, fmt)
    if best:
        im = _loads(best[1])
        return im, best[2]
    return None, fmt


def hevc_to_png(data, dst):
    ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not ff:
        return False
    pos = -1
    for sig in (b"\x00\x00\x00\x01", b"\x00\x00\x01"):
        pos = data.find(sig)
        if pos >= 0:
            break
    h = dst + ".hevc"
    open(h, "wb").write(data[pos:] if pos >= 0 else data)
    try:
        r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", h, "-frames:v", "1", dst],
                           capture_output=True, timeout=120)
        return r.returncode == 0 and os.path.exists(dst)
    finally:
        try:
            os.unlink(h)
        except OSError:
            pass


def save_image(im, fmt, dst_base):
    """Normalize to PNG/JPEG and write; returns final path or None."""
    try:
        os.makedirs(os.path.dirname(dst_base), exist_ok=True)
        im = im.convert("RGB")
        if fmt in ("jpg", "jpeg"):
            dst = dst_base + ".jpg"
            im.save(dst, "JPEG", quality=92)
        else:
            dst = dst_base + ".png"
            im.save(dst, "PNG")
        return dst
    except Exception:
        return None
