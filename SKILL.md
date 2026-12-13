---
name: wechat-local-export
description: Read your own WeChat chat history and attachments on a Windows PC by decrypting the local SQLCipher4 databases of WeChat/Weixin 4.x. Use when asked to open/read/export/search WeChat messages, a conversation with a contact, or chat images/screenshots/files.
whenToUse: The user asks to read their own WeChat messages, export a chat, find a contact's messages, extract chat images/screenshots/files, or OCR WeChat screenshots on this machine.
metadata:
  platforms: Windows
  wechat: "4.0 - 4.1.x (Weixin.exe); legacy 3.x not covered"
---

# WeChat local export (Windows, Weixin 4.x)

Extract the current user's own chat history from the local WeChat databases. Everything stays on
this machine. Only handle the account that is logged in on this PC.

## Safety and scope

- Only the user's own data. Never decrypt, upload, or share another person's chats, and never
  publish DBs/keys/images.
- Delete plaintext working copies (decrypted DBs, exported jsonl, decoded images) after delivery.
- Some public tools were removed for compliance; do not redistribute third-party binaries. Use the
  third-party projects listed in `references/keys.md` as tools only.
- Public info on WeChat internals can be stale. Verify each step (counts, timestamps, SQLite open,
  PIL load) instead of trusting assumptions.

## Environment

- WeChat/Weixin must be running and logged in (the DB keys live in its process memory). Same Windows
  user is enough on most builds; run elevated only if `OpenProcess` fails.
- Python 3.10+: call `load_workspace_dependencies` for its Python, then
  `pip install pycryptodome zstandard pypdf pillow rapidocr-onnxruntime` (only what you need).
- ffmpeg on PATH is needed only for HEVC/wxgf images.

## Workflow

### 1. Locate data and account

```bash
python scripts/find_wechat.py
```

Prints candidate roots (`Documents/xwechat_files`, `Documents/WeChat Files`), per-account dirs, and
`db_storage/message` freshness. The active account is the one whose `message_0.db` was just written.
Top-level folders inside `xwechat_files/<wxid>_xxxx/`: `db_storage/`, `msg/`, `config/`, `temp/`.

### 2. Extract DB keys

```bash
python scripts/extract_keys.py --db-dir "C:/Users/<you>/xwechat_files/<wxid>_xxxx/db_storage" --out keys.json
```

The script auto-clones `TANGandXUE/wcdb-key-tool` into `tools/` if absent and runs its Windows
runtime `Config.Cipher` scan (verified on 4.1.15.56: 24/24 DBs). Output format:
`{"message\\message_0.db": {"enc_key": "<64hex>", "salt": "<32hex>"}, ...}`.
If the scan finds nothing (newer build), fall back to the Frida route in `references/keys.md`
(4.1.11+ keeps only a passphrase; hook the codec-config function, `rcx[0:32]` = password, then
`enc_key = PBKDF2-HMAC-SHA512(password, salt16, 256000)`).

### 3. Decrypt databases (SQLCipher4 + WAL)

```bash
python scripts/decrypt_databases.py --db-dir "<...>/db_storage" --keys keys.json --out work/decrypted
```

Handles AES-256-CBC, page 4096, reserve 80 (IV 16 + HMAC 64), per-DB salt/enc_key, and patches
current-cycle WAL frames. Verify: each output opens with `sqlite3` and has tables.

### 4. Export a conversation

Find the contact `wxid` first (from `contact/contact.db`: `remark`, `nick_name`, `alias`), then:

```bash
python scripts/export_messages.py --decrypted work/decrypted --wxid wxid_target --name "Name" \
    --out work/export --since 2026-09-01
```

Outputs `work/export/<name>.jsonl` and `<name>.md`. Handles `Name2Id` sender mapping,
`local_type & 0xFFFFFFFF`, WCDB columns compressed with zstd (`WCDB_CT_*` = 4, magic `28 b5 2f fd`),
quote replies, files, images/voice placeholders.

### 5. Export plain attachment files

`msg/file/<YYYY-MM>/` stores files with their original names (unencrypted):
`python scripts/export_files.py --account-dir "<...>/<wxid>_xxxx" --out work/files --since 2026-08 --keywords "paper,table,zip"`.

### 6. Decrypt chat images (V2 format)

1. Get the 16-byte image AES key from the Weixin process memory (see `references/keys.md`;
   it appears only after images were viewed).
2. `python scripts/decrypt_images.py --account-dir "<...>" --decrypted work/decrypted \
   --aes-key <16 chars> --out work/images`
3. Mapping rule: `msg/attach/<md5(chat_wxid)>/<YYYY-MM>/Img/<image_md5>{,_t,_h,_orig}.dat`.
   Match images to messages through `message/message_resource.db` (`MessageResourceInfo` +
   `MessageResourceDetail`, type 262145=thumb / 65537=hd / 131073=orig, compare sizes).
   V2 = `[6B magic][4B aes_size][4B xor_size][1B pad]` + AES-128-ECB + raw + XOR tail.
   **The XOR key is per file** (0x88, 0x37, 0x11, 0xbf, ...): derive from the JPEG `FFD9` / PNG
   `IEND` tail, brute-force 256 keys with PIL validation if derivation fails, and convert `wxgf`
   HEVC with ffmpeg. Prefer `_h` (PNG) or `_orig`; use `_t` only as fallback.

### 7. OCR screenshots (optional)

```bash
python scripts/ocr_images.py --images work/images --out work/ocr --workers 4
```

Parallel RapidOCR, downscales to <=1280 px. OCR is slow on text-dense screenshots (~10 s/image);
run it in the background and never block the main answer on it.

### 8. Search

```bash
python scripts/search_messages.py --jsonl work/export/x.jsonl --kw "arxiv,预印本,挂" --context 3
```

## Verification checklist

- Keys: number of matched salts equals DB count; each DB decrypts and opens.
- Messages: time range and per-day counts look plausible; newest message matches `session/session.db`.
- Images: every file passes `PIL.Image.load`; total count equals the image-message count.
- Contact: `remark`/`nick_name` search is case- and alias-sensitive; also try `contact_fts`.

## Pitfalls (full list in references/pitfalls.md)

- WAL frames from older cycles have stale salts; only patch frames whose salt equals the WAL header.
- Sender semantics differ per DB: `message_0` uses `Name2Id` rowids; older DBs may use role 1/2.
- `message_content`/`source` may be zstd-compressed; check `WCDB_CT_*` = 4.
- Image XOR key varies per file; HEVC `wxgf` frames may decode to a blank first frame.
- Chat attachments are not encrypted in `msg/file/`; images/voice are.
- OCR quality on small/artistic text is low; cross-check numbers against original images.
- Keep the plaintext working dir outside the user's thesis/repo workspace, then delete it.

## References

- `references/schema.md` — WeChat 4.x DB layout, tables, attachment paths, image/wal formats.
- `references/keys.md` — version-by-version key routes, Frida hook recipe, third-party projects.
- `references/pitfalls.md` — detailed failure modes and fixes.
