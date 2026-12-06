# 本地 Agent 起步底座（不含模型）

一个小型 Python CLI Agent 模板：通过 OpenAI-compatible Chat Completions API 调用你自己的模型 API；本地加载 `skills/*/SKILL.md`；默认只提供严格限定在 `workspace/` 内的只读文件工具；使用 SQLite 保存会话；记录 JSONL 操作日志。

改编自 Manus 技能库里的 `local-agent-starter`，按这台 Mac 的实际情况改过：模型选项、扩展工具、工作流、定时、记忆、沙箱加固、测试和文档。**不含模型权重**，也不在 Mac 本地部署任何大模型。

**版本：v0.2.2**（2026-12-06）——v0.2.1 采纳参考包 `agent-three-layers-reference.zip` 里的依赖派发、任务状态机、人工确认门；v0.2.2 补一个真实的多依赖示例（`examples/e01-video-workflow-plan.json`，6 项、含扇入依赖），并把 `workspace/` 下的运行时数据移出版本库。

## 组件

- **Agent 编排**：`src/local_agent/agent.py`，管理模型请求、工具调用循环、上下文和会话。
- **工作流**：`src/local_agent/workflow.py`，按计划分波次并行派活（`depends_on`）、逐项校验、失败返工（最多 3 次），报告写进 `workspace/runs/`；运行状态写进 SQLite 状态机（`task_state.py`），`--status <run-id>` 可查。
- **人工确认门**：`src/local_agent/approval.py`，交互模式下调扩展工具前先问你，点头才执行。
- **记忆**：`src/local_agent/memory.py`，读/追加 `workspace/MEMORY.md`。
- **API 适配**：`src/local_agent/api.py`，兼容常见 `/v1/chat/completions` 形式；不同提供商的请求格式可能需要改适配器。
- **技能加载**：从 `skills/` 读取 `SKILL.md` 元数据并做简单关键词匹配；具体技能建议分次加入，避免一次塞入过多内容。
- **工具层**：默认只提供列出工作区文件、读取工作区文本、列出技能；未实现浏览器。扩展工具（shell / 写文件 / 联网）见 `docs/EXTENSIONS.md`，默认关闭。
- **持久化**：SQLite 保存消息（WAL 模式）；`logs/audit.jsonl` 记录请求与工具调用事件。
- **安全边界**：工作区路径限制、请求超时、工具参数校验、环境变量密钥、日志不记录 API Key。
- **macOS 支持**：`macos/` 里有 launchd 定时安装/删除、低权限账户创建/恢复/代跑。

## 快速启动（macOS）

需要 Python 3.10 或更新版本（`python3 --version` 先确认；不够就用 Homebrew 装一个新版，或用 ComfyUI Desktop 自带的 Python 3.13）。

```bash
cd local-agent-starter
bash setup.sh          # 建 venv、装包、生成 .env、解压技能包
# 编辑 .env：二选一，填 Colab vLLM 或商业 API（见 .env.example 里的注释）
source .venv/bin/activate
python -m local_agent --message "列出工作区中的文件"
python -m local_agent --workflow examples/workflow-plan.json   # 工作流：并行派活+校验+返工
python3 tests/test_loop.py   # 自检：桩 API 服务器，不用真实模型
```

只用标准库，无额外 Python 依赖。程序会从当前目录读取 `.env`（若存在）；也可以直接设置环境变量。请勿把 `.env` 或 API 密钥提交到 Git。

## 模型怎么配

`.env.example` 里写了两种，**只填一种**：

- **Colab vLLM（你自己的）**：填当次的 cloudflared 隧道地址 + 当次 Key，`MODEL=Qwen3-8B`。部署方法见 `colab-vllm-dual-deploy` 技能。注意每次重开 Colab 都要换地址和 Key；余额 24.03 CU（2026-12-03 断开时），A100 约 13 CU/小时，跑之前先确认续费日或充值。
- **商业 API**：填服务商的 base URL + Key + 模型名。

模型必须支持 OpenAI 风格的工具调用（`tools` / `tool_calls`）；纯文本模型只能聊天，调不了工具。

## 定时与低权限运行

```bash
bash macos/install-schedule.sh morning 3600 "检查工作区并把新文件列出来"
bash macos/remove-schedule.sh morning
bash macos/create-agent-user.sh    # 低权限账户 localagent（先问你确认）
bash macos/run-as-agent.sh --message "列出工作区中的文件"
```

说明见 `macos/README.md`、`docs/SCHEDULING.md`、`docs/SANDBOX.md`。注意：定时任务用同一个 `.env`，Colab vLLM 的话跑的时候会话必须开着。

## 导入已下载技能

`local-agent-skills-bundle.zip` 是 Manus 的技能资料包（16 个技能，含 `workflow-composer`、`automation-and-scheduling`、`triggers`、`webdev` 等），`setup.sh` 会把它解压到 `skills/.local-agent-skills-bundle/`。也可以手动把别的技能文件夹放进 `skills/`，例如：

```text
skills/
  data-analysis/SKILL.md
  deep-research/SKILL.md
  ...
```

**重要**：加载器仅读取 `SKILL.md`，不会自动执行技能目录中的脚本。技能说明可能引用 Manus 专用工具；接入本地 Agent 前，请把这些调用改写为你明确实现并授权的工具。包里的索引原话："这些目录用于查看、学习和移植技能流程，不是独立可执行应用，也不会安装 Agent 框架、模型或第三方服务。"

`skills/workspace-guide/` 是一个能直接用的示例技能：教 Agent 用只读工具回答工作区的问题。

## API 兼容性

默认调用 `API_BASE_URL/v1/chat/completions` 并使用 OpenAI 风格 `messages`、`tools`、`tool_calls` 字段。若提供商使用不同协议，请仅修改 `api.py`。API 服务必须支持工具调用才能使用工具循环；纯文本模型可扩展为单轮模式。

## 权限原则

- 初始工具只读且只能访问 `workspace/`。
- 不要把本地 Agent 暴露到公网；不要直接开放任意命令执行。
- 新增文件写入、浏览器、MCP、云盘或邮件工具前，先定义最小权限和人工确认策略。
- 对外发送、删除、购买、发布等不可逆操作必须在工具执行前展示确切内容并取得人工确认。
- 可配置独立低权限操作系统账户运行（`macos/create-agent-user.sh`）。

## 文档

- `docs/HOW-IT-WORKS.md`：Muse / Manus / 本地 Agent 的内部工作对照、能力边界、模型选择、路线图。
- `docs/WORKFLOW.md`：工作流（拆任务 → 并行派活 → 逐项校验 → 返工）。
- `docs/SCHEDULING.md`：launchd 定时。
- `docs/MEMORY.md`：跨会话记忆。
- `docs/SANDBOX.md`：沙箱三级加固。
- `docs/EXTENSIONS.md`：扩展工具（shell / 写文件 / 联网）的护栏与开启方法。

## 目录

```text
src/local_agent/   Agent、API、工作流、记忆、技能、工具、安全及存储代码
skills/            放入技能文件夹（含示例 workspace-guide）
workspace/         Agent 可读取的资料范围（含 MEMORY.md 跨会话记忆）
data/              SQLite 会话数据库
logs/              审计日志
docs/              内部工作、能力边界、工作流、定时、记忆、沙箱、扩展工具说明
tests/             自检（桩 API 服务器，不用真实模型）
macos/             launchd 定时、低权限账户脚本
examples/          工作流计划示例
local-agent-skills-bundle.zip   Manus 技能资料包（setup.sh 解压用）
agent-three-layers-reference.zip   三层业务逻辑参考实现（v0.2.1 采纳来源）
```

这只是底座模板，不包含模型权重、浏览器自动化、MCP 服务或云端集成。
