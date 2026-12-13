# Pitfalls and verification (WeChat 4.x local export)

Verified on Weixin 4.1.15.56 / Windows 11. Everything below happened in practice; check before
trusting a step.

## Keys

- `0 hex patterns` from a memory scan means the version no longer caches `x'<hex>'`; switch routes.
- Keys are per database (`enc_key`) but the account passphrase is shared; do not reuse one DB's
  `enc_key` for another.
- WeChat may restart/update: re-extract keys if a DB fails the page-1 HMAC.
- No admin rights are usually needed (same Windows user); use an elevated shell only if
  `OpenProcess` fails.

## Decryption

- Copy the live `.db` and `.db-wal` before decrypting; WeChat writes while it runs.
- WAL files are preallocated (often 4 MB) and keep stale frames from earlier checkpoint cycles.
  The 32-byte WAL header salt at bytes 16..24 identifies the current cycle; patch only frames whose
  header salt matches, otherwise you overwrite fresh pages with stale ones.
- A `0 frames` WAL patch is normal after a checkpoint (the main DB already holds the data).
- Always verify with `sqlite3`: open read-only and count tables. A corrupt page may still let the
  file open but fail on some tables.

## Messages

- Scan **all** shards (`message_0..N.db`): a chat can have rows in more than one, and the table name
  is `Msg_<md5(wxid)>` in every shard.
- `real_sender_id` semantics differ: `message_0`-style DBs map to `Name2Id.rowid`; older DBs may
  encode role 1/2 and the two roles can be swapped between DBs. Verify with a known anchor message
  before attributing senders.
- `local_type` has flags in the high 32 bits: use `local_type & 0xFFFFFFFF` for the base type; the
  high bits carry app-message subtypes (6 file, 19 chat record, 57 quote).
- `message_content` and `source` can be zstd-compressed (`28 b5 2f fd`, `WCDB_CT_* = 4`).
  `compress_content` is often the compressed variant used by FTS.
- Messages deleted locally are not recoverable from these DBs; `DeleteInfo` tables only mark them.
- Timestamps are Unix seconds; sort by `create_time`/`sort_seq`.

## Attachments

- `msg/file/<YYYY-MM>/` files are plain (original name, unencrypted) — no key needed. Duplicate
  names are common; keep the month dir when copying.
- Files can be large (GBs); filter by keyword/month before copying.
- Voice is in `message/media_0.db` `VoiceInfo.voice_data` as raw SILK v3 (`#!SILK_V3`), not
  encrypted; decode with a SILK decoder and optionally ASR.
- Video lives in `msg/video/<YYYY-MM>/`; thumbnails might be `.dat`-encrypted.

## Images

- Local dir is `msg/attach/<md5(chat_wxid)>/<YYYY-MM>/Img/`; the filename stem is **not** the
  `<img md5>` from the message XML. Match by `message_resource.db` sizes
  (`131073`=orig, `65537`=hd, `262401`/`262145`=thumb), or by mtime near the message time.
- V2 decode: `[6B magic][4B aes_size LE][4B xor_size LE][1B pad]` + AES-128-ECB (PKCS7, aligned up
  to 16) + raw middle + XOR tail. **The XOR key is per file**, not fixed: observed 0x88, 0x37,
  0x11, 0xBF. Derive it from the expected ending (JPEG `FF D9`, PNG `IEND`); if derivation fails,
  brute-force 256 keys and validate by a full PIL decode + non-trivial pixel variance.
- `_h.dat` is usually PNG (best for OCR), `_t.dat` is a small JPEG, original `.dat` is HEVC inside a
  `wxgf` container. ffmpeg often decodes a *blank first frame*; try multiple XOR keys and pick the
  frame with pixel variance.
- Some images exist only as `_t` + orig (no `_h`); a valid `.jpg`/`wxgf` header is not proof of a
  correct XOR key — always run `PIL.Image.load()` and check the image makes sense.
- The image AES key is available only after the user has viewed images in WeChat; otherwise open a
  few images first.

## OCR

- RapidOCR on text-dense screenshots is slow (~10 s/image at 1280 px); run 4 parallel workers and
  never block the main answer.
- Downscaling to 1024–1280 px is a good speed/quality tradeoff; tables with tiny fonts may need the
  original resolution.
- OCR confuses digits/symbols; cross-check numbers against the original image before quoting.

## Privacy and cleanup

- Export only the logged-in account's chats; never include other accounts found in `xwechat_files`.
- Keep plaintext working copies outside the user's project/workspace, then delete decrypted DBs,
  exported jsonl/markdown, decoded images, OCR text, and keys unless the user asks to keep them.
- Never upload DBs/keys/images anywhere.

## Verification checklist

1. `keys.json` covers all `*.db` in `db_storage` and every DB opens in sqlite.
2. Exported message count and date range look plausible; newest message matches `session.db`.
3. Image total equals the number of image messages; all files pass `PIL` load.
4. Spot-check 2–3 messages (text, image, quote) against the WeChat client.
