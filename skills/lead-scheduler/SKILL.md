---
name: lead-scheduler
description: >-
  Reserved portable skill for an autonomous lead scheduler that calls the same
  advance(job, action) API as a human. Null tick for now. Use when wiring
  lead-scheduler or autonomous lead.
---

# Lead 调度（预留）

## 现状

`tick(state) -> None`。不注册则永不调用。

## 将来

读全局状态，调用与人相同的 `advance`（如 `start_discover`、提醒 `select`）。
`job.origin` 可为 `lead`。

## 约束

不为 Lead 单独做事件总线；状态机仍是唯一编排面。
