# Key extraction routes for WeChat 4.x on Windows

The DB encryption is SQLCipher4: AES-256-CBC, page 4096, reserve 80 (IV 16 + HMAC 64),
HMAC-SHA512. Each database has its own random 16-byte salt (file header) and therefore its own
32-byte `enc_key`. The account-level secret is a 32-byte **password/passphrase**; for 4.1.11+
`enc_key = PBKDF2-HMAC-SHA512(password, salt16, 256000, 32)`.

## Route A — 4.0 to ~4.1.10: memory pattern scan

WCDB caches the derived key as an ASCII literal in `Weixin.exe` memory:
`x'<64 hex enc_key><32 hex salt>'`. Scan readable process memory for `x'...'` and HMAC-verify each
candidate against the DB page 1. This is what `328336690/wechat-decrypt` (`find_all_keys.py`) does.
No admin, same user is enough on most builds.

## Route B — 4.1.11+: passphrase only (Frida / debugger)

Memory scanning finds **0** patterns on newer builds because only the passphrase stays resident,
and it is computed once at login.

1. **Spawn** the process (attach misses the early derivation):
   `frida.spawn([r"C:\Program Files\Tencent\Weixin\Weixin.exe"])`, attach, load script, resume.
2. Hook the **codec-config function** in `Weixin.dll` (the one that validates the `"MMV1"` magic
   / WCDB cipher config). Its RVA changes per version; 4.1.12.26 was `0x3486140`. To re-locate:
   search the DLL for the `MMV1` dword/string, find code references, or check a maintained repo
   for your exact version (see projects below).
3. At function entry, `rcx` (args[0]) points to a struct whose **first 32 bytes are the password**.
   Read it, then for every DB: `enc_key = PBKDF2-HMAC-SHA512(password, salt, 256000, 32)` and verify
   with the SQLCipher page-1 HMAC.
4. Notes: this function is high-frequency (tens of thousands of calls); dedupe by `rcx`. Some builds
   have anti-hook checks — early spawn capture is safer. Debugger alternative: break at the same
   RVA and read RCX (4.1.12+) or RDX+8 (4.1.1.x).

## Route C — runtime object scan (worked on 4.1.15.56)

`TANGandXUE/wcdb-key-tool` scans the process for `Config.Cipher` objects and decodes candidate
`x'<key><salt>'` fragments, HMAC-verifying against the DBs. On 4.1.15.56 this matched **24/24**
databases; it is the fastest route when it works. Usage (Windows script):

```
python wcdb_key_tool_windows.py extract --db-dir <...>/db_storage --output keys.json
```

If it reports 0 keys, fall back to Route B.

## Route D — image AES key (for chat images only)

WeChat 4.0+ V2 `.dat` images use a separate 16-byte ASCII AES key, loaded into `Weixin.exe`
memory when images are viewed. Scan readable RW memory for 16/32-char alphanumeric candidates,
test `AES-128-ECB` decryption of the first ciphertext block, and accept a candidate whose plaintext
starts with a known image magic (`FF D8 FF`, `89 50 4E 47`, `wxgf`, ...). If nothing is found,
open 2–3 images in WeChat first, then re-scan.

## Public projects (as of 2026-11-30; verify before use)

| Project | Notes |
|---|---|
| [LC044/WeChatMsg](https://github.com/LC044/WeChatMsg) (~42k stars) | 留痕 chat export (HTML/CSV), long-running; version support varies |
| [xaoyaoo/PyWxDump](https://github.com/xaoyaoo/PyWxDump) (~9.6k) | classic 3.x dumper; repository description now "删库"; PyPI forks exist |
| [sjzar/chatlog](https://github.com/sjzar/chatlog) (~9.2k) | Go chat-log tool/HTTP/MCP; **code removed** after a WeChat compliance letter (README only since 2025-10-20) |
| [328336690/wechat-decrypt](https://github.com/328336690/wechat-decrypt) (~155) | WeChat 4.0 DB decryptor, monitor, MCP server; image V2 decode logic (MIT) used here |
| [TANGandXUE/wcdb-key-tool](https://github.com/TANGandXUE/wcdb-key-tool) (~738) | cross-platform key extraction; Windows runtime `Config.Cipher` scan (MIT) |
| [stargazer-2026/wechat-4.1.12-decrypt](https://github.com/stargazer-2026/wechat-4.1.12-decrypt) (~19) | Frida spawn hook + PBKDF2 for 4.1.12 (offsets version-specific) |
| [AyaReiOwO/wechat-4.1.15-key-capture](https://github.com/AyaReiOwO/wechat-4.1.15-key-capture) (~5) | Frida hook specifically for 4.1.15, HMAC-verified (2026-11) |
| [Thearas/wechat-db-decrypt-macos](https://github.com/Thearas/wechat-db-decrypt-macos) (~626) | macOS arm64 4.1 database decryption |
| [qiaodogbear/ChatTrace](https://github.com/qiaodogbear/ChatTrace) (~16) | Frida-based 4.1.11+ toolchain: key capture, DB decrypt, Web UI, offline V2 image/voice decode (MIT) |
| [ssq123123/weixin-db-decrypt-panel](https://github.com/ssq123123/weixin-db-decrypt-panel) (~25) | 4.1.9 local decrypt + read-only visualization panel |

Unavailable: `0xlane/wechat-dump-rs` returns HTTP 451 in many regions (removed).

## Rules

- Only decrypt the logged-in user's own account on this machine.
- Prefer maintained tools; pin versions; offsets/format change with WeChat updates.
- Keep keys out of repositories and chat exports; delete them after the task.
- Some tools were removed for compliance reasons; respect their licenses and do not redistribute
  binaries you downloaded.
