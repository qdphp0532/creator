---
name: fit-check
description: >-
  Judges whether collected materials can support the brief before writing:
  verdict ok/thin/no, gaps, and suggested scope narrowing. Use when checking
  topic fit, 可行性, creator fit stage, or fit-check.
---

# 写前可行性（Fit Check）

判断「当前材料能否撑住 brief」；与成稿 QA 分离。

## 输入

- `brief`
- sources 摘要（标题+要点，不必全文）

## 输出

```json
{
  "verdict": "ok | thin | no",
  "gaps": ["…"],
  "narrow_to": "建议缩小的断言范围",
  "override": false
}
```

## 做法

见 [references/prompt.md](references/prompt.md)。

宿主规则：`thin`/`no` 默认不能进 style；允许人 `override_fit`（`override=true`）。

## 不做

不改 brief、不写正文、不跑红线。
