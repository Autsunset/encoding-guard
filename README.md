# Encoding Guard — 编码守护技能

[![skill](https://img.shields.io/badge/Claude%20Code-Agent%20Skill-blue)](SKILL.md)
[![encoding](https://img.shields.io/badge/encoding-GBK%20%7C%20UTF--8-red)](.)

> 标准 Claude Code **Agent Skill**。防止 AI 编码工具修改非 UTF-8 源文件时导致乱码。

## 这是什么

C/C++ 遗留项目中,源文件常混用 GBK、GB2312、Shift-JIS、Latin1、UTF-8 等编码。AI 工具(Claude Code / Codex / Cursor)默认按 UTF-8 读写,遇到 GBK 文件会:

```
原文件(GBK) → AI按UTF-8读取(乱码) → AI基于乱码修改 → 按UTF-8写回 → 文件永久损坏
```

本技能通过 **detect → backup → transcode → edit → transcode-back → verify** 流程,确保文件编码在 AI 编辑前后保持不变。

## 目录结构

```
encoding-guard/
├── SKILL.md                    # 标准 Agent Skill 定义(带 frontmatter,自动触发)
├── README.md                   # 本文档(给人看)
└── scripts/
    ├── encoding_helper.py      # 编码检测/转码工具
    └── check_encoding.py       # 编码校验工具(含 git 对比)
```

## 安装到 Claude Code

Claude Code 识别 skill 的标准位置是 `.claude/skills/<name>/`。把本目录放进去即可:

**项目级**(仅当前项目生效):
```bash
# Windows (cmd)
mklink /D D:\Project\.claude\skills\encoding-guard D:\Project\encoding-guard
# 或 Git Bash / Linux
ln -s /d/Project/encoding-guard /d/Project/.claude/skills/encoding-guard
```

**用户级**(所有项目生效):
```bash
# Git Bash
ln -s /d/Project/encoding-guard ~/.claude/skills/encoding-guard
```

> 也可直接复制目录(不用符号链接),但后续更新需重新复制。

安装后,Claude Code 会根据 `SKILL.md` 的 `description` 字段**自动触发**:当你要编辑 C/C++ 源文件,或提到编码/乱码/GBK/UTF-8 时,本技能会被加载。

## 依赖

```bash
pip install chardet
```

## 使用

### 自动触发(推荐)

安装后无需手动调用。Claude 在编辑 `.cpp/.h` 等源文件前会自动加载本技能并按流程操作。

### 手动使用脚本

```bash
# 1. 全量扫描(改动前必做)
python scripts/check_encoding.py

# 2. 检测单文件
python scripts/encoding_helper.py detect src/legacy.cpp

# 3. 修改非 UTF-8 文件的标准流程
python scripts/encoding_helper.py to-utf8 src/legacy.cpp
#    → 对 src/legacy.cpp.utf8 执行修改
python scripts/encoding_helper.py from-utf8 src/legacy.cpp.utf8 --encoding GBK
python scripts/check_encoding.py src/legacy.cpp
rm src/legacy.cpp.utf8
```

## 快速判断项目是否需要本技能

```bash
python scripts/check_encoding.py --no-git
```

- 全是 `✅ UTF-8` → 项目已统一,本技能可跳过(或建 `.encoding-utf8-only` 标记)。
- 出现 `⚠️ GBK` 等 → 强烈建议安装本技能。

## 升级路径

本技能是**软约束**(靠 AI 自觉)。如发现 AI 仍会改坏文件,升级为硬约束:

| 方案 | 强度 | 说明 |
|---|---|---|
| **本技能 (Agent Skill)** | 软 | AI 自觉遵守,零侵入 |
| **Hooks 守卫** | 硬 | `.claude/settings.json` 配 PreToolUse/PostToolUse,自动拦截 |
| **Git pre-commit** | 硬 | `.gitattributes` + hook,拒绝编码改变的提交 |
| **全项目统一 UTF-8** | 根治 | `iconv` 批量转 + MSVC `/utf-8` 编译选项 |

## 许可

MIT
