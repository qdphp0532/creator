---
name: topic-discovery
description: >-
  Generates and ranks rough article topic ideas from a user direction, pasted
  brief, or optional platform search hits. Use when discovering 选题, brainstorming
  topics, creator discover stage, or topic-discovery.
---

# 选题发现（Topic Discovery）

从「方向」产出可挑选的粗选题列表；人选一题后固化 brief。

## 输入

- `direction`：探索方向（必填，除非用户已给完整 brief）
- 可选：平台搜索摘要列表（无 collection 时为空）

## 输出

`TopicIdea[]`，每项至少含：

```json
{
  "id": "i…",
  "title": "一句话选题",
  "hook": "为何此刻值得写",
  "why": "读者是谁、要解决什么",
  "source": "ai | platform | user",
  "refs": []
}
```

## 做法

见 [references/prompt.md](references/prompt.md)。

规则摘要：

- 一轮无工具快模型即可；不要在本 skill 内开检索循环
- 筛掉：太短/太长、套话标题、彼此重复、与方向无关
- 目标至少 5 条可用粗选题；平台结果只作引子，不直接当终稿选题

## 工具约定（宿主实现）

| 工具/动作 | 作用 |
|---|---|
| （可选）平台搜索结果注入 | 由 material-research / collection 提供摘要 |
| 无 | 本阶段模型不调用写作工具 |

## 不做

雷达热榜入库、自主选题会、批准流程（人 `select_topic` 在宿主状态机完成）。
