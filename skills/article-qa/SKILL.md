---
name: article-qa
description: >-
  Post-draft quality gate: deterministic redlines plus material-backed claim
  checks; supports accept or revise with injected notes. Use when QA-ing an
  article, 质检, 红线, creator qa stage, or article-qa.
---

# 成稿质检（Article QA）

写后两层检查：确定性红线 + 材料对照核要点。

## 输入

- 正文 Markdown
- sources / notes 摘要
- 可选：上一轮 QA 意见（revise 回流）

## 输出

```json
{
  "blocking": [{"type": "…", "quote": "…"}],
  "hints": [{"type": "…", "examples": []}],
  "claim_issues": [{"claim": "…", "problem": "…"}],
  "ok_to_accept": false
}
```

## 做法

见 [references/redlines.md](references/redlines.md) 与 [references/prompt.md](references/prompt.md)。

宿主：存在 blocking 时默认不可 `accept` 为最终交付；`revise` 回 writing 并注入意见。

## 不做

不代替主笔改全文；不引入多 agent 核查编队（本包保持轻量）。
