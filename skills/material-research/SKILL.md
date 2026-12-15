---
name: material-research
description: >-
  Searches platforms, reads article full text, and files reference materials into
  a job workspace (sources/notes) plus a short coverage summary. Use when
  researching materials, 搜材料, creator research stage, or material-research.
---

# 材料研究（Material Research）

为已锁定的 brief 搜集、阅读并入库参考材料，产出「能写什么 / 还缺什么」摘要。

## 输入

- `brief`
- 已有 `sources/`（可为空）
- 可选 collection 凭证

## 输出

- 写入 `sources/` 的材料记录
- 可选 `notes/`
- 摘要：`can_cover[]`、`gaps[]`

## 做法

见 [references/prompt.md](references/prompt.md)。

无 collection key 时：只整理用户粘贴/文件材料，并在摘要里标明「未做平台检索」。

## 工具约定（宿主实现）

| 工具 | 作用 |
|---|---|
| `platform_search` | 平台关键词搜索 |
| `read_article` | 读全文 |
| `save_source` / `list_sources` / `read_source` | 材料库 |
| `save_note` | 笔记 |

## 不做

不写正文、不定风格、不做成稿质检。
