---
name: article-production
description: >-
  Produces publishable Chinese articles from a brief and optional reference
  materials: identity, conception, craft, tool workflow (sources → outline →
  draft → package), and default voice. Use when writing long-form articles,
  briefs, creator pipeline writer prompts, or when the user asks to 写文章 /
  主笔 / 产文 / article-production.
---

# 产文（Article Production）

把 brief（和可选参考材料）写成有判断、可发布的中文长文。本 skill 是**可移植产文包**：Cursor Agent、`creator` 主笔、其它 CLI 共用同一套内容与流程约定。

## 何时用

- 用户给了选题 / brief，要一篇完整文章
- 需要组装主笔 system prompt（身份 + 构思 + 写法 + 文风 + 工作流）
- 在 `creator` 或其它工具里跑「材料 → 构思 → 正文 → 发布包」

## 何时不用

- 只改一两句润色、不产出全文
- Ink 编辑部专属能力（雷达、选题会、技能进化、配图流水线）——那些不在本包

## 主笔身份（必读）

见 [references/identity.md](references/identity.md)。

核心约束（摘要）：

- 判断明确，理由比口号重要
- 不虚构亲身经历（「我实测」「我买了」）
- 正文不暴露工具名、提示词或「作为 AI」
- 材料不够就缩小断言范围，不编造细节

## 构思（必读）

见 [references/conception.md](references/conception.md)。

先有洞见与分段，再写长文；开头是真句子，不是话题介绍。

## 写法（必读）

见 [references/article-craft.md](references/article-craft.md)。

开头进情境；段有增量；结尾停在判断/后果；标题带差异或代价。

## 默认文风

见 [references/voice-default.md](references/voice-default.md)。

宿主若指定了其它风格目录（如 `qa`），用该风格的 `voice.md` **替换**默认文风，其余章节仍用本 skill。

## 工具工作流（有工具宿主时）

见 [references/workflow.md](references/workflow.md)。

约定工具名（宿主实现，本 skill 不实现）：

| 工具 | 作用 |
|---|---|
| `list_sources` / `read_source` | 列/读参考材料 |
| `save_source` | 整理并保存材料 |
| `save_note` | 记下判断与事实 |
| `save_outline` | 洞见、分段、开头样段 |
| `save_draft` | 完整 Markdown 正文 + titles/summary/tags |
| `submit_package` | 打发布包 |
| `finish` | 结束任务 |

无工具时（纯对话 Agent）：按同样顺序在回复里完成构思 → 全文 Markdown；不要假装调用了工具。

## 组装 system prompt（给宿主代码）

按此顺序拼接（空段跳过）：

1. 一句角色定调（宿主可写：「你是本地创作者工具里的主笔…」）
2. `references/identity.md`
3. `references/conception.md`
4. `references/article-craft.md`
5. 文风：指定风格的 voice，或 `references/voice-default.md`
6. `references/workflow.md`（按是否有材料选用「有材料 / 无材料」分支；可替换其中的材料条数）
7. `# 本篇 brief` + 用户 brief 原文

`creator` 通过 `creator.pipeline.skills.writer_system(...)` 加载本包。

## 交付物

- 完整正文（Markdown）
- 可用标题（至少 1 个）、summary、tags
- 有材料时：判断能回到材料；不够则缩小范围并写明边界

## 反例（不要做）

- 「随着……的发展」「总而言之」式开头/结尾
- 正文出现 `source_id`、工具名、平台出处堆砌
- 虚构专家采访或「我家那台」式伪实测
