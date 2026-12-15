# Creator 创作链路任务落地文档

状态：**方案已定；全部能力按可移植 Skill 建模；流水线宿主逻辑待接**  
日期：2026-12-14  
范围：人驱动流水线补齐；雷达 / 自主 Lead 延后，仅预留接口

---

## 1. 背景与目标

### 现状

`creator` 已是本地创作者工具雏形：

- CLI / 本机 Web / 未来 Desktop 共用 pipeline
- 能力实质只有 **主笔**：`brief → AgentLoop → package`
- 参考材料靠人粘贴 / 本地文件；无选题发现、无平台检索、无可行性门禁、无风格推荐、无成稿质检

### 目标

补齐一条可交付的人驱动链路：

```text
方向/brief → 发现选题 → 人选一题 → 搜索材料 → 可行性检查
  → 推荐并确认风格 → 主笔写作 → 成稿质检 → 发布包
```

CLI、Web、未来 Desktop、以及以后的雷达 / Lead，都只调用同一套阶段 API，不各写一套流程。

### 非目标（本阶段明确不做）

| 不做 | 说明 |
|---|---|
| 雷达实现 / 热榜入库 | 只留 `NullRadar` 与字段 |
| 自主 Lead 醒来调度 | 只留 `LeadScheduler` 空实现 |
| 选题会、技能进化、范文库 | 属于 Ink 编辑部 |
| 配图流水线 | 后续另开 |
| guided 大纲画布 | Ink `design/console-redesign`；creator 用线性阶段 |
| 从 agent_loop `import ink` | 可移植代码，不绑仓库依赖 |

---

## 2. 产品原则

1. **人驱动**：阶段边界必须由人确认；Agent 只在阶段内部工作。
2. **一条状态机**：所有入口（CLI / HTTP / 未来 Lead）只调用 `advance(job, action)`。
3. **与 Ink 平级**：参考能力模式，不复制编辑部产品。
4. **降级可用**：无 collection key 时平台搜索降级提示，粘贴材料仍能走完全程。
5. **为 Lead 预留、不为 Lead 过度设计**：`origin` + Protocol 空实现即可，不上事件总线。
6. **能力 = 可移植 Skill**：选题、材料、可行性、风格、产文、质检、雷达/Lead 预留均以 `skills/<id>/` 为唯一内容源；Python 只加载与编排，不堆长提示词。

---

## 3. 端到端流程

```mermaid
flowchart TD
  intake[intake_方向或brief] --> discover[discover_粗选题]
  discover --> select[select_人选一题]
  select --> research[research_搜索与读材料]
  research --> fit[fit_可行性]
  fit -->|不够| research
  fit -->|够或强制覆盖| style[style_推荐风格]
  style --> writing[writing_主笔]
  writing --> qa[qa_红线与材料对照]
  qa -->|revise| writing
  qa -->|accept| done[done_发布包]

  radarHook[Radar_预留] -.-> discover
  leadHook[Lead_预留] -.-> select
```

### 捷径

- 用户已有明确 brief + 材料：可跳过 `discover`，直接进入 `research` 或材料齐后进 `fit`。
- 用户指定 `--style`：可跳过推荐，直接 `confirm_style`。

---

## 4. Job 状态机

数据仍落在 `CREATOR_HOME/jobs/<id>/job.json` + workspace（本阶段不上 SQLite）。

### 4.1 stage 定义

| stage | 含义 | 人确认动作 | 进入下一 stage |
|---|---|---|---|
| `intake` | 有方向或 brief | `start_discover` / `lock_brief` | `discover` 或 `research` |
| `discover` | 粗选题列表已生成 | `select_topic` | `research` |
| `research` | 搜索、读文、材料入库 | `run_fit` | `fit`（检查中）或停留补料 |
| `fit` | 可行性报告已出 | `confirm_fit` / `override_fit` / 退回 research | `style` 或 `research` |
| `style` | 风格候选已出 | `confirm_style` | `writing` |
| `writing` | 主笔运行中或已交稿 | （自动进入 qa，或人中断） | `qa` |
| `qa` | 红线 + 材料对照 | `accept` / `revise` | `done` 或 `writing` |
| `done` | 有可接受的 package | — | — |

### 4.2 job.json 必填 / 预留字段

```json
{
  "id": "…",
  "stage": "intake",
  "origin": "user",
  "direction": "",
  "brief": "",
  "style": null,
  "topic_id": null,
  "signal_ids": [],
  "ideas": [],
  "fit": null,
  "style_recommendations": [],
  "qa": null,
  "status": "queued",
  "created_at": "…"
}
```

| 字段 | 本阶段 | 后续雷达 / Lead |
|---|---|---|
| `origin` | 固定 `"user"` | `"radar"` / `"lead"` |
| `topic_id` | 人选选题后可填本地 idea id | 对齐外部选题库 |
| `signal_ids` | `[]` | 雷达信号 id 列表 |
| `direction` | 用户输入的探索方向 | Lead / 雷达传入的 focus |

### 4.3 扩展点（先写 Protocol + 空实现）

路径建议：`src/creator/pipeline/ext.py`（名称实现时可调整）。

```python
class TopicSource(Protocol):
    async def list_candidates(self, direction: str) -> list[TopicIdea]: ...

class RadarSource(Protocol):
    async def scan(self) -> list[Signal]: ...

class LeadScheduler(Protocol):
    async def tick(self, state: dict) -> None: ...

class NullRadar:
    async def scan(self) -> list: return []

class NullLeadScheduler:
    async def tick(self, state: dict) -> None: return None
```

约束：业务代码只依赖 `advance` 与上述 Protocol；禁止在主路径写 `if lead_enabled` 分叉业务逻辑。

---

## 5. 各阶段规格

### 5.1 Discover — 获取 / 搜索选题

统一结构 `TopicIdea`：`id`, `title`, `hook`, `why`, `source`（`ai` | `platform` | `user`）, `refs`。

| 入口 | 行为 | 依赖 |
|---|---|---|
| 用户粘贴 brief | 可跳过 discover | 无 |
| AI 粗选题 | 方向 → 一轮无工具快模型 → 筛短/重复 | `CREATOR_API_*` |
| 平台搜索选题 | 关键词 → `platform_search` → 标题/摘要候选 | `CONTENT_COLLECTION_*`；无 key 则跳过并提示 |

人选 `select_topic` 后固化 `brief`。可选轻量 `develop`：读 1–2 篇全文加厚 brief（不做 Ink 全套主编 agent）。

**验收**：给定方向能产出 ≥5 条不重复粗选题；无 collection 时仍能仅靠 AI 出题。

### 5.2 Research — 搜索材料

- 工具：`platform_search` / `read_article`（薄封装进 `creator/integrations/collection`，移植自 Ink，不 import ink）
- 人：粘贴、`add-material`、`--material-file`（已有）
- 产出：`sources/` + `notes/` + 一页摘要「能写什么 / 还缺什么」

**验收**：有 key 时能搜、读、入库；无 key 时仅人工材料路径可用且错误信息明确。

### 5.3 Fit — 写前可行性（与成稿 QA 分离）

输入：`brief` + sources 摘要。  
输出：

```json
{
  "verdict": "ok | thin | no",
  "gaps": ["…"],
  "narrow_to": "建议缩小的断言范围",
  "override": false
}
```

规则：

- `ok` → 可 `confirm_fit`
- `thin` / `no` → 默认不能进 style；允许 `override_fit`（记 `fit.override=true`）

**验收**：材料明显不足时 verdict 不为 `ok`；override 后可进入 style 且审计字段可查。

### 5.4 Style — 推荐写作风格

- 目录：`src/creator/styles/<id>/style.json`（`label`, `purpose`, `choose_when`）+ `voice.md`
- 推荐：brief + 材料类型 × 各风格 `choose_when` → Top-N + 理由
- 人 `confirm_style`；或 CLI `--style` 跳过
- 种子：保留 `default`，另迁 1–2 个 Ink 风格（优先 `qa`）

**验收**：同一 brief 给出有序推荐且理由可读；指定 style 可跳过。

### 5.5 Writing — 主笔

- 复用现有 `run_job`；仅当 style 已确认且 stage 允许时启动
- 系统提示带上 Fit 摘要与材料约束
- 写作阶段以已确认材料为主；补搜可配置上限，防止吃光时限
- 本批不做 critic / fact_checker 子 agent（质检放 QA）

**验收**：现有「brief + 材料 → package」行为在状态机下仍可通过；无 confirm_style 不能开写。

### 5.6 QA — 成稿质检

两层：

1. **确定性红线**（移植精简版 Ink `redlines`）：过程泄漏、假采访、出处痕迹等 → `qa.blocking`
2. **材料对照**：一轮模型，列出正文断言 vs 来源不符项

动作：`accept` → `done`；`revise` → 回 `writing` 并注入 QA 意见。  
package 在存在 blocking 且未 accept 时不可视为最终交付。

**验收**：故意植入红线句能被拦；`revise` 后主笔能读到意见。

---

## 6. CLI / HTTP 契约（同一状态机）

### CLI（目标形态）

```bash
creator new --direction '…'          # 或 --brief '…'
creator discover JOB
creator select JOB --idea ID
creator research JOB
creator fit JOB
creator styles JOB
creator confirm-style JOB <style_id>
creator write JOB
creator qa JOB
creator accept JOB | creator revise JOB
creator show JOB
creator add-material JOB …           # 已有，保留
```

兼容：保留现有 `creator write --brief` 作为「快捷路径」（内部自动走 lock_brief → 默认 style → writing），但完整链路以分阶段命令为准。

### HTTP

| 方法 | 路径 | 作用 |
|---|---|---|
| POST | `/api/jobs` | 创建（direction 或 brief） |
| POST | `/api/jobs/{id}/discover` | 生成粗选题 |
| POST | `/api/jobs/{id}/select` | 锁定选题 |
| POST | `/api/jobs/{id}/research` | 跑材料阶段 |
| POST | `/api/jobs/{id}/materials` | 已有，保留 |
| POST | `/api/jobs/{id}/fit` | 可行性 |
| POST | `/api/jobs/{id}/styles` | 风格推荐 |
| POST | `/api/jobs/{id}/confirm-style` | 确认风格 |
| POST | `/api/jobs/{id}/run` | 主笔 |
| POST | `/api/jobs/{id}/qa` | 质检 |
| POST | `/api/jobs/{id}/advance` | 通用动作（accept / revise / override_fit…） |
| GET | `/api/jobs/{id}` | 状态 |

Web：阶段按钮调用上述 API，不重做 Ink 控制台。

---

## 7. 批次与任务拆分（开发时按此开做）

### Batch 0 — 文档（本文件）

- [x] 流程、状态机、扩展点、非目标写清
- [ ] 开发启动时：在 README「本阶段范围」链到本文

### Batch 1 — Stage 骨架

- [ ] `job.stage` + `advance(action)` + 非法跳转拒绝
- [ ] CLI/API 桩（可先空实现各阶段）
- [ ] `TopicSource` / `NullRadar` / `NullLeadScheduler` 落位
- [ ] 现有 `write --brief` 接到状态机快捷路径
- [ ] 测试：阶段转移、非法动作（假服务）

### Batch 2 — Discover + Style

- [ ] AI 粗选题 + 筛重
- [ ] 风格目录扩容（+ `qa` 种子）与推荐器
- [ ] `select` / `confirm_style`
- [ ] 测试：出题、推荐、确认

### Batch 3 — Research + Fit

- [ ] `integrations/collection` 薄封装
- [ ] research 阶段搜读入库 + 摘要
- [ ] FitCheck + override
- [ ] 无 key 降级测试；有 key 的真实试写（手工，不进 CI）

### Batch 4 — QA + package 门禁

- [ ] redlines 精简移植
- [ ] 材料对照核要点
- [ ] accept / revise
- [ ] blocking 时最终交付门禁
- [ ] 测试：红线命中、revise 回流

### 建议真实试写节点

Batch 3 完成后、Batch 4 开始前：选一个真实 brief，走 discover→research→fit→style→write，记录 job id 与问题清单。

---

## 8. 风险

| 风险 | 应对 |
|---|---|
| Collection 密钥缺失 | 平台路径降级；粘贴材料保底 |
| 照搬 Ink 主笔过重 | 主笔保持瘦；能力按阶段外挂 |
| 为 Lead 过度设计 | 只留 Protocol + `origin`/`signal_ids` |
| `write --brief` 与分阶段双路径混乱 | 快捷路径内部仍写完整 stage 轨迹，便于调试 |

---

## 9. 后续：雷达 / Lead 如何挂上（仅接口约定）

1. 实现 `RadarSource.scan()` → 产出 `Signal`，可转成 `TopicIdea` 或写入 `signal_ids`。
2. 实现 `LeadScheduler.tick`：读全局状态，调用与人相同的 `advance`（例如代发 `start_discover` / 提醒人 `select`）。
3. 新建 job 时 `origin=radar|lead`；**不**新增第二套 job 模型。
4. 人驱动路径行为不变。

---

## 10. 参考

- 本仓库现状：`src/creator/pipeline/job.py`、`cli.py`、`README.md`
- 方案讨论稿：Cursor plan `creator_pipeline_fill`
- Ink（只读参考，勿绑依赖）：`agent_loop` 的 collection、redlines、`ideas.py`、风格 `choose_when`


---

## 11. 可移植 Skills（架构已定）

目录说明见 [`skills/README.md`](../skills/README.md)。

| Skill | 阶段 | 状态 |
|---|---|---|
| `topic-discovery` | discover | 规格包已建 |
| `material-research` | research | 规格包已建 |
| `fit-check` | fit | 规格包已建 |
| `style-recommend` | style | 规格包已建 |
| `article-production` | writing | 已接 `writer_system` |
| `article-qa` | qa | 规格包已建 |
| `radar-scan` | 预留 | 空契约 |
| `lead-scheduler` | 预留 | 空契约 |

加载器：`creator.pipeline.skillpack`（`load_skill` / `skill_for_stage` / `list_skills`）。

硬约束：新增或改提示词只改对应 skill 包；宿主 PR 若只加长字符串 prompt 应被拒。
