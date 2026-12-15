# Creator 可移植 Skills

**原则：每项能力都是独立可移植的 Agent Skill。**

- 目录：`skills/<skill-id>/SKILL.md` + 可选 `references/`
- 宿主（`creator` CLI/Web/Desktop、Cursor Agent、未来 Lead）只加载与编排，不把提示词写死在 Python 里
- 可单独拷贝任一 skill 目录到其它项目或个人 Agent Store
- `creator` 运行时从本目录（开发）或 wheel 内 `creator/skills_data/`（安装）读取

## 能力 ↔ Skill 对照

| Skill id | 流水线阶段 | 状态 |
|---|---|---|
| `topic-discovery` | discover | 规格已写，逻辑待接 |
| `material-research` | research | 规格已写，逻辑待接 |
| `fit-check` | fit | 规格已写，逻辑待接 |
| `style-recommend` | style | 规格已写，逻辑待接 |
| `article-production` | writing | 已接 `writer_system` |
| `article-qa` | qa | 规格已写，逻辑待接 |
| `radar-scan` | 预留 | 空实现约定 |
| `lead-scheduler` | 预留 | 空实现约定 |

## 包结构约定

```text
<skill-id>/
  SKILL.md           # name / description / 何时用 / 输入输出 / 工具约定
  references/        # 提示词与细则（宿主按 SKILL 说明拼接）
```

`name` 必须与文件夹名一致（小写、连字符）。

## 宿主约定

1. 业务能力的 prompt / 规则以 skill 包为唯一真相源。
2. Python 只做：加载 skill、提供工具、跑状态机 `advance`。
3. 新增能力 = 新增 `skills/<id>/`，再在 pipeline 挂载；禁止只在 `.py` 里堆长提示词。
