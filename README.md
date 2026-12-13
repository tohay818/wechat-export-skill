# wechat-export-skill

Export your own WeChat/Weixin 4.x chat history locally on Windows — designed as an **Agent IDE Skill** for Claude Code, DSH, and similar AI coding assistants.

English | [中文](README_CN.md)

---

## ✨ Features

- **WeChat 4.x Support** — Works with the latest Weixin 4.0–4.1.x on Windows
- **Complete Pipeline** — Key extraction → DB decryption → Message export → Image decryption → OCR
- **Agent IDE Integration** — Can be invoked directly by Claude Code / DeepSeek Harness as a skill
- **V2 Image Format** — Decrypts the new AES+XOR encrypted chat images
- **Privacy First** — Everything runs locally; no data leaves your machine

## 📦 What's Included

```
├── scripts/
│   ├── find_wechat.py        # Locate WeChat data directories
│   ├── extract_keys.py       # Extract DB encryption keys from memory
│   ├── decrypt_databases.py  # Decrypt SQLCipher4 databases
│   ├── export_messages.py    # Export conversations to JSONL/Markdown
│   ├── export_files.py       # Export plain attachment files
│   ├── decrypt_images.py     # Decrypt V2 format chat images
│   ├── v2dec.py              # V2 image decryption core
│   ├── ocr_images.py         # OCR screenshots with RapidOCR
│   └── search_messages.py    # Search exported messages
├── references/
│   ├── schema.md             # WeChat 4.x database schema
│   ├── keys.md               # Key extraction methods by version
│   └── pitfalls.md           # Common issues and solutions
├── SKILL.md                  # Agent IDE skill definition
└── NOTICE.md                 # Legal notice and attribution
```

## 🚀 Quick Start

### Prerequisites

- Windows 10/11
- Python 3.10+
- WeChat/Weixin 4.x running and logged in

### Installation

```bash
git clone https://github.com/tohay818/wechat-export-skill.git
cd wechat-export-skill
pip install pycryptodome zstandard pillow
```

### Basic Workflow

```bash
# 1. Find your WeChat data directory
python scripts/find_wechat.py

# 2. Extract encryption keys (WeChat must be running)
python scripts/extract_keys.py --db-dir "C:/Users/<you>/xwechat_files/<wxid>/db_storage" --out keys.json

# 3. Decrypt databases
python scripts/decrypt_databases.py --db-dir "<db_storage_path>" --keys keys.json --out work/decrypted

# 4. Export a conversation
python scripts/export_messages.py --decrypted work/decrypted --wxid <contact_wxid> --name "Friend" --out work/export

# 5. (Optional) Decrypt images
python scripts/decrypt_images.py --account-dir "<wxid_path>" --decrypted work/decrypted --aes-key <key> --out work/images
```

## 🤖 Use as Agent IDE Skill

This project is designed to work with AI coding assistants like Claude Code or DeepSeek Harness.

1. Copy the folder to your skills directory (e.g., `~/.dsh/skills/wechat-local-export`)
2. The AI assistant can now invoke it when you ask to "export WeChat messages" or "read my chat history"

## ⚠️ Important Notes

- **Only for your own data** — Never use this to access another person's chats
- **Delete working copies** — Remove decrypted DBs and exported files after use
- **Legal responsibility** — You are responsible for complying with WeChat's terms and local laws
- **WeChat updates** — The format may change between versions; verify each step

## 🔗 Related Projects

This skill builds upon or references:

- [TANGandXUE/wcdb-key-tool](https://github.com/TANGandXUE/wcdb-key-tool) — Key extraction tool
- [328336690/wechat-decrypt](https://github.com/328336690/wechat-decrypt) — V2 image format research

## 📄 License

MIT License — See individual script headers for specific attributions.
