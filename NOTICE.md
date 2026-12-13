# NOTICE — wechat-local-export skill

This skill is a collection of procedures and scripts for reading **your own** WeChat 4.x data on a
Windows machine you control. It is not a product, and it comes with no warranty.

## Scope and legal note

- Use only on accounts you own and are logged into on this computer.
- Do not use it to access another person's chats, to bypass WeChat's security, or to redistribute
  chat data, decrypted databases, keys, or images.
- WeChat's terms and local law may restrict extracting local data; you are responsible for how you
  use the output. Some public projects in this space were removed after compliance requests — this
  skill references them as tools, and does not include their code or binaries.
- Delete plaintext working copies (decrypted DBs, exported messages, decoded images, OCR text,
  keys) after the task unless the user asks to keep them.

## Attribution

- `scripts/v2dec.py` adapts the WeChat 4.x V2 image format description and decode logic from
  [328336690/wechat-decrypt](https://github.com/328336690/wechat-decrypt) (MIT), and adds per-file
  XOR-key derivation, brute-force validation, and HEVC handling.
- `scripts/extract_keys.py` orchestrates
  [TANGandXUE/wcdb-key-tool](https://github.com/TANGandXUE/wcdb-key-tool) (MIT) for the Windows
  runtime key scan; it is downloaded at run time into `tools/`, not vendored here.
- The Frida/passphrase extraction background in `references/keys.md` summarizes publicly shared
  findings from
  [stargazer-2026/wechat-4.1.12-decrypt](https://github.com/stargazer-2026/wechat-4.1.12-decrypt),
  [AyaReiOwO/wechat-4.1.15-key-capture](https://github.com/AyaReiOwO/wechat-4.1.15-key-capture) and
  related projects. No third-party code is copied into this skill.

## Scripts are examples

The scripts are written for Windows with Python 3.10+. They assume the layout described in
`references/schema.md`; inspect the paths before running, and verify every step with the checklist
in `references/pitfalls.md`. WeChat changes its formats between releases.
