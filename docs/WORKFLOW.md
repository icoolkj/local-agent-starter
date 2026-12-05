# 工作流：拆任务 → 并行派活 → 逐项校验 → 返工

`src/local_agent/workflow.py`，对标我做 E01 的方法。用法：

```bash
source .venv/bin/activate
python -m local_agent --workflow examples/workflow-plan.json
# 报告写到 workspace/runs/<run-id>/report.md（另有 report.json）
```

## 计划文件（JSON）

```json
{"name": "workspace-check", "items": [
  {"id": "A", "task": "列出工作区里的文件，并用一句话介绍 README.md 的内容",
   "checks": ["提到了 README.md", "列出了工作区文件"]},
  {"id": "B", "task": "根据 A 的结果，总结工作区里有几类文件",
   "checks": ["提到了文件数量"], "depends_on": ["A"]}
]}
```

- `id`：自取，用于报告里认项；不写会自动生成。
- `task`：交给 Agent 的任务原文。
- `checks`：这项的验收标准，不写就默认一条"任务按要求完成"。
- `depends_on`：依赖的项 ID 列表；依赖项全部通过后这项才跑（见下）。

## 依赖与分波次

- 每一轮只跑"依赖全部通过"的项，叫一个波次（wave）；依赖项通过后，依赖它的项进入下一波次。
- 依赖项未通过（3 次都不过）：依赖它的项**不跑**，直接标"未通过"，原因写"dependency failed: <依赖 ID>"。
- 环依赖（A 依赖 B、B 依赖 A）和依赖不存在的项，在读计划时就拒绝，工作流不启动。
- 没有 `depends_on` 的计划和以前一样：所有项第一波一起跑。

## 任务状态

每次工作流的状态写进 SQLite（`task_state.py`，和会话同一个数据库文件）：

`queued → planned → running → verifying → rework → completed/failed`

- 每次流转都记一条事件（含当时在派哪批、哪项返工），非法流转直接报错，不会悄悄改写历史。
- 中途崩掉或被中断的运行，状态会停在当时的那一步，查得到：
  ```bash
  python -m local_agent --status <run-id>   # run-id 见报告文件名或 report.json
  ```
- 报告（`workspace/runs/<run-id>/report.md`）里也有每项的状态和尝试次数。

## 循环规则

1. 所有 item 并行跑（`AGENT_MAX_WORKERS`，默认 3；模型端要扛得住这么多并发调用）。
2. 每项跑完，模型自己当校验员：按 checks 逐条判通过/不通过，给一句话理由。
3. 不通过就返工：把失败原因贴回任务里重跑，最多 3 次。
4. **3 次都不过 = 能力边界**：停下来，标成"未通过"，写进报告，不再烧调用次数（和短剧分镜表的"同一模型失败 3 次就换模型或降级"同一条规则）。
5. 报告里每项都有状态、尝试次数、失败原因和结果摘要，方便人复判。

## 诚实边界

- 校验员和干活的是**同一个模型**，自己验自己。模型会漏掉人眼能看出的毛病——和 E01 一样，校验是底线，不是 verdict，报告是给你复判用的。
- 返工只在任务文本层面加失败原因，不会自动换模型、换工具、改技能；真到边界了，换方案得你来定。
- 工作流里的子任务不写进跨会话记忆（`record_memory=False`），只记整次工作流的一条审计事件；想留长期要点，手写进 `workspace/MEMORY.md` 的"长期要点"一节。
