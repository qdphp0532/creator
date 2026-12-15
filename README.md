# Creator

本地创作者流水线（UI 无关核心）：**brief → 主笔 AgentLoop → 发布包**。

与 [`agent_loop`](../agent_loop)（Ink 编辑部）平级：参考其 agent 引擎与写稿模式，不绑定雷达/选题会/控制台。后续 Web / Desktop / CLI 都调用同一套 pipeline。

## 快速开始

```bash
cd creator
uv sync
cp .env.example .env   # 填 CREATOR_API_KEY（OpenAI 兼容）
uv run creator doctor
uv run creator write --brief '父母第一次独居，怎么选一台好用的电饭煲'
uv run creator show JOB_ID
```

数据目录默认：`~/.creator`（macOS 也可用 `~/Library/Application Support/Creator`）。发布包在 `CREATOR_HOME/jobs/<id>/package/`。

## 本机 Web

```bash
uv run creator serve
# 打开终端打印的 http://127.0.0.1:7360/?t=...
```

CLI 与 Web 共用同一 pipeline 与数据目录。

## 测试（不联网）

```bash
uv run pytest -q
```

## 布局

```text
src/creator/
  agent/       # 从 Ink 迁入的通用 agent 核
  pipeline/    # job / workspace / package / skills
  tools/       # notes / writing / publish
  providers/   # OpenAI 兼容 Chat Completions
  cli.py       # creator write | show | doctor
skills/
  article-production/  # 可移植产文 Agent Skill（SKILL.md）
```

## 可移植 Skills

**所有能力都以独立 Agent Skill 实现**，目录在 [`skills/`](skills/README.md)：

选题发现、材料研究、可行性、风格推荐、产文、质检，以及雷达/Lead 预留。

- Cursor / 其它 Agent：按需加载单个 `skills/<id>/`
- `creator`：`skillpack.load_skill` / `skill_for_stage`；主笔已接 `article-production`
- 文风覆盖仍用 `styles/<id>/`；不把提示词写死在 Python

详见 [docs/pipeline-roadmap.md](docs/pipeline-roadmap.md)。

## 本阶段范围

已做：CLI/Web 创作模式、参考材料（粘贴/文件）、本机 HTTP API、默认风格、文本发布包。  
未做：检索配图、guided 大纲确认、Desktop 壳、自主 Lead/雷达。
