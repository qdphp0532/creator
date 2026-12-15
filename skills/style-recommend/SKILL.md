---
name: style-recommend
description: >-
  Recommends writing styles by matching brief and material type to each style's
  choose_when; returns ranked candidates with reasons. Use when choosing 文风,
  style recommendation, creator style stage, or style-recommend.
---

# 风格推荐（Style Recommend）

根据 brief 与材料形态，对 `styles/<id>/style.json` 的 `choose_when` 做匹配排序。

## 输入

- `brief`
- 可选：材料类型摘要
- 风格目录元数据列表：`id`, `label`, `purpose`, `choose_when`

## 输出

```json
{
  "recommendations": [
    {"id": "qa", "score": 0.9, "reason": "…"}
  ]
}
```

## 做法

见 [references/prompt.md](references/prompt.md)。

人选 `confirm_style` 或 CLI `--style` 跳过本 skill。

## 不做

不修改风格文件、不写正文。
