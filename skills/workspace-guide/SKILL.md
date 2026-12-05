---
name: workspace-guide
description: "当用户需要了解工作区里有什么文件、或让 Agent 读工作区里的资料回答问题时使用本技能；触发词包括工作区、列出文件、读文件、资料、workspace。"
---

# Workspace Guide

工作区是本地 Agent 唯一能读写的资料范围。回答任何"工作区里有什么"的问题时，先调工具确认，不要凭记忆猜。

## 工具

- `list_workspace_files`：列出工作区文件（可指定子目录）。先列目录，再决定读哪个文件。
- `read_workspace_text`：读一个 UTF-8 文本文件。单个文件超过 1 MB 会被拒绝；先用 `list_workspace_files` 确认大小，再分段读。
- `list_skills`：列出已安装技能的名字和描述。用户问"你会什么"时调它，不要凭空列举。

## 边界

- 只读工具只能读工作区内的文件，不能读工作区外的路径，也不能执行命令、写文件或联网。
- 扩展工具（`run_shell` / `write_workspace_text` / `web_fetch`）默认关闭；开启方法与风险见 `docs/EXTENSIONS.md`。
- 不要把 `.env`、密钥、Token 写进回答或日志；工具结果里出现密钥要打码再复述。
- `workspace/MEMORY.md` 是跨会话记忆：每次运行自动读前 4000 字，成功后自动追加一条记录；长期要点由用户手写，见 `docs/MEMORY.md`。

## 工作流程

1. 用户问工作区内容：`list_workspace_files`，必要时进子目录再列一次。
2. 用户问某个文件的内容：`read_workspace_text`，按原文摘要回答，注明文件名。
3. 回答里说清楚结论来自哪一次工具调用；没有工具结果佐证的，不要说"已完成"。
