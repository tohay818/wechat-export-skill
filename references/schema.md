# WeChat 4.x local data layout (Windows)

Verified against Weixin 4.1.15.56 on Windows 11 (account `wxid_..._7e3a`).

## Roots

| Path | Content |
|---|---|
| `%USERPROFILE%\Documents\xwechat_files\` | default 4.x data root (may be elsewhere; check 微信设置→文件管理) |
| `xwechat_files\all_users\` | shared config, head images, `login/<wxid>/key_info.db`, `sqlite/` |
| `xwechat_files\<wxid>_<hash>\` | one account: `db_storage/`, `msg/`, `config/`, `cache/`, `temp/` |
| `%APPDATA%\Tencent\xwechat\` | client config, plugins, `login/<wxid>/key_info.dat`, logs |
| `%USERPROFILE%\Documents\WeChat Files\<wxid>\` | legacy 3.x data (Msg3.0.db etc.) — not covered here |

`db_storage/` subdirs: `message/`, `contact/`, `session/`, `general/`, `favorite/`, `sns/`,
`emoticon/`, `head_image/`, `hardlink/`, `bizchat/`, `chatbot/`, `solitaire/`, `third_app_icon/`.

## Message DBs

- Shards: `message/message_0.db` … `message_N.db` (newest data usually in `message_0.db`; older
  shards may hold the same chat's older messages, so always scan all shards).
- Per-chat table: `Msg_<md5(contact_wxid)>` (16 hex chars).
- `Msg_*` columns: `local_id, server_id, local_type, sort_seq, real_sender_id, create_time,
  status, upload_status, download_status, server_seq, origin_source, source, message_content,
  compress_content, packed_info_data, WCDB_CT_message_content, WCDB_CT_source`.
- `local_type & 0xFFFFFFFF` is the base type: 1 text, 3 image, 34 voice, 43 video, 47 emoji,
  49 app message (subtype in the high 32 bits: 6 file, 19 chat record, 57 quote, 5 link),
  10000 system, 50 VoIP.
- Sender: `real_sender_id` → `Name2Id.rowid` in **message_0-style DBs**; older DBs may encode
  role 1/2 instead (verify with an anchor message; do not assume).
- `message_content` / `source` can be **zstd** compressed when `WCDB_CT_* = 4` (magic `28 b5 2f fd`).
  `compress_content` is often the FTS/compressed variant.
- WAL: `message_0.db-wal` is preallocated (4 MB) and may contain frames from multiple checkpoint
  cycles. The WAL header salt (bytes 16..24) identifies the current cycle; patch only frames whose
  header salt matches. Frame layout: 24-byte header (pgno u32 BE at 0, salt1 at 8, salt2 at 12) +
  4096-byte encrypted page.

## Other DBs

- `message/message_resource.db`: `ChatName2Id` (rowid → wxid), `MessageResourceInfo`
  (message_id, chat_id, message_create_time, message_local_id, message_local_type),
  `MessageResourceDetail` (resource_id, message_id, type, size, data_index, packed_info).
  `type` bit flags identify variants: `262145`/0x40001 thumb, `65537`/0x10001 hd, `131073`/0x20001 orig.
  Use the **sizes** to match a message's image to local `.dat` files.
- `contact/contact.db`: `contact` (username, alias, remark, nick_name, local_type),
  `name2id`, `chat_room`, `chatroom_member`; `contact_fts.db` has FTS indexes.
- `session/session.db`: `SessionTable` (username, summary, last_timestamp, sort_timestamp,
  last_msg_type, ...) — good for checking the newest message time.
- `message/media_0.db`: `VoiceInfo` stores raw SILK v3 voice blobs (`voice_data`) keyed by
  (chat_name_id, create_time, local_id, svr_id) — voice is NOT encrypted there.

## Attachments

- `msg/file/<YYYY-MM>/` — files with **original names, unencrypted** (PDF/PPTX/XLSX/ZIP/…).
- `msg/video/<YYYY-MM>/` — videos by date.
- `msg/attach/<md5(chat_wxid)>/<YYYY-MM>/Img/<md5>{.dat,_t.dat,_h.dat,_orig.dat}` — encrypted
  images. `<md5>` in the comment/XML (`<img md5=...>`) is the **CDN** md5, not the local filename;
  local stems differ. Match by message_resource sizes, or by file mtime near message time.
- V2 image format: `[6B magic 07 08 "V2" 08 07][4B aes_size LE][4B xor_size LE][1B pad]`
  + `AES-128-ECB(header[15:15+align(aes_size)])` (PKCS7) + raw middle + XOR tail (`xor_size`).
  **XOR key is per file**; derive from JPEG `FF D9` / PNG `IEND` tail or brute force 256 keys.
  `_h.dat` → PNG, `_t.dat` → JPEG thumb, original `.dat` → HEVC in a `wxgf` container
  (convert with ffmpeg after stripping to the first NAL start code; first frame may be blank).
- V1 image format: magic `07 08 "V1" 08 07`, fixed AES key `cfcd208495d565ef`.
- Older XOR-only `.dat`: single-byte XOR derived from known image magic.

## Key material

- 4.0–4.1.10: WCDB caches `x'<64hex enc_key><32hex salt>'` strings in `Weixin.exe` memory.
- 4.1.11+: only a 32-byte passphrase is kept; derive per DB with
  `PBKDF2-HMAC-SHA512(passphrase, salt16, 256000, 32)`.
- See `keys.md` for extraction routes and public tools.
