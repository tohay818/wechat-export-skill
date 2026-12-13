# wechat-export-skill

在 Windows 本地导出你自己的微信 4.x 聊天记录 —— 设计为 **Agent IDE Skill**，可被 Claude Code、DeepSeek Harness 等 AI 编程助手直接调用。

[English](README.md) | 中文

---

## ✨ 特性

- **支持微信 4.x** — 适配最新的 Windows 微信 4.0–4.1.x
- **完整流程** — 密钥提取 → 数据库解密 → 消息导出 → 图片解密 → OCR
- **Agent IDE 集成** — 可作为 Skill 被 AI 助手直接调用
- **V2 图片格式** — 支持新版 AES+XOR 加密的聊天图片
- **隐私优先** — 所有操作在本地完成，数据不外传

## 📦 项目结构

```
├── scripts/
│   ├── find_wechat.py        # 查找微信数据目录
│   ├── extract_keys.py       # 从内存提取数据库密钥
│   ├── decrypt_databases.py  # 解密 SQLCipher4 数据库
│   ├── export_messages.py    # 导出聊天记录为 JSONL/Markdown
│   ├── export_files.py       # 导出未加密的附件文件
│   ├── decrypt_images.py     # 解密 V2 格式聊天图片
│   ├── v2dec.py              # V2 图片解密核心
│   ├── ocr_images.py         # 使用 RapidOCR 识别截图
│   └── search_messages.py    # 搜索导出的消息
├── references/
│   ├── schema.md             # 微信 4.x 数据库结构
│   ├── keys.md               # 各版本密钥提取方法
│   └── pitfalls.md           # 常见问题与解决方案
├── SKILL.md                  # Agent IDE Skill 定义
└── NOTICE.md                 # 法律声明与归属
```

## 🚀 快速开始

### 环境要求

- Windows 10/11
- Python 3.10+
- 微信 4.x 正在运行并已登录

### 安装

```bash
git clone https://github.com/tohay818/wechat-export-skill.git
cd wechat-export-skill
pip install pycryptodome zstandard pillow
```

### 基本流程

```bash
# 1. 查找微信数据目录
python scripts/find_wechat.py

# 2. 提取密钥（微信必须正在运行）
python scripts/extract_keys.py --db-dir "C:/Users/<用户名>/xwechat_files/<wxid>/db_storage" --out keys.json

# 3. 解密数据库
python scripts/decrypt_databases.py --db-dir "<db_storage路径>" --keys keys.json --out work/decrypted

# 4. 导出聊天记录
python scripts/export_messages.py --decrypted work/decrypted --wxid <联系人wxid> --name "好友" --out work/export

# 5.（可选）解密图片
python scripts/decrypt_images.py --account-dir "<wxid路径>" --decrypted work/decrypted --aes-key <密钥> --out work/images
```

## 🤖 作为 Agent IDE Skill 使用

本项目设计用于 Claude Code、DeepSeek Harness 等 AI 编程助手。

1. 将文件夹复制到 skills 目录（如 `~/.dsh/skills/wechat-local-export`）
2. AI 助手即可在你要求「导出微信聊天记录」或「读取我的聊天」时调用它

## ⚠️ 注意事项

- **仅限个人数据** — 请勿用于访问他人聊天记录
- **及时删除** — 使用后删除解密的数据库和导出文件
- **法律责任** — 请自行遵守微信用户协议和当地法律
- **版本变化** — 微信更新可能导致格式变化，请验证每一步

## 🔗 相关项目

本项目基于或参考了以下项目：

- [TANGandXUE/wcdb-key-tool](https://github.com/TANGandXUE/wcdb-key-tool) — 密钥提取工具
- [328336690/wechat-decrypt](https://github.com/328336690/wechat-decrypt) — V2 图片格式研究

## 📄 许可证

MIT License — 各脚本文件头部有具体归属说明。
