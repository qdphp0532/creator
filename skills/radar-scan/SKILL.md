---
name: radar-scan
description: >-
  Reserved portable skill for hotspot radar scanning. Currently a null
  contract so hosts can register RadarSource later without rewriting the job
  model. Use when implementing or wiring radar-scan.
---

# 雷达扫描（预留）

## 现状

空实现：`scan() -> []`。不落热榜、不改 job。

## 将来输出

`Signal[]`，可转为 `TopicIdea` 或写入 `job.signal_ids`。

## 约束

- 与人驱动路径共用 `advance`；不另造 job 模型
- 实现本 skill 前不要在主路径写 `if radar_enabled` 业务分叉
