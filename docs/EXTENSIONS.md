# 扩展工具（默认关闭）

默认的本地 Agent 只有 3 个只读工具：列文件、读文件、列技能。开扩展后多 3 个：

| 工具 | 能做什么 | 不能做什么 |
|---|---|---|
| `run_shell` | 在工作区内跑一条白名单里的只读命令 | 不拼串、不管道、不重定向、不 sudo、不删改 |
| `write_workspace_text` | 在工作区内写一个 UTF-8 文本文件 | 不写 `.env`、不写任何凭证文件、不出工作区 |
| `web_fetch` | 抓一个公开 http(s) 网页的文本 | 不带凭证、不访问内网/127.0.0.1/`*.local` |

## 开启

```bash
# .env 里改一行
AGENT_ENABLE_EXTRA_TOOLS=1
```

不开时，模型即使想调这 3 个工具也会被拒绝（`extra tools are disabled`），审计日志里会记下来。

## run_shell 的护栏

`security.py` 里三层检查，缺一不可：

1. **单条简单命令**：出现 `;`、`&&`、`||`、`|`、`>`、`<`、`$()`、反引号、换行直接拒绝。
2. **黑名单**：`sudo`、`rm`、`mkfs`、`dd`、`kill`、`chmod`、`chown`、`ssh`、`scp`、`nc`、`shutdown`、`reboot`、管道给 `sh` 的 `curl`/`wget`，一律拒绝。
3. **白名单**：第一个词必须在 `ls pwd echo cat head tail wc grep find file stat diff sort uniq date du df which python3 pip git ffmpeg ffprobe tree` 里。
   - `git` 只放行 `status log diff show branch rev-parse`。
   - `pip` 只放行 `list`。

执行时用 `subprocess.run`（不用 shell 解析）、工作目录锁定在工作区、默认 30 秒超时（最多 120 秒）、输出截断到 10000 字符。

**要加命令**：改 `security.py` 的 `SHELL_ALLOW`，一次加一个，先想清楚它能不能删改东西。

## write_workspace_text 的护栏

- 路径必须在工作区内（`confined_path`，`../` 逃不出去）。
- 文件名是 `.env`、`credentials.json`、`secrets.json`，或后缀是 `.key`、`.pem`、`.p12`、`.pfx`，一律拒绝。
- 单文件上限 1 MB；父目录不存在会自动建。

## web_fetch 的护栏

- 只放行 `http`/`https`；`localhost`、`127.*`、`10.*`、`192.168.*`、`172.16–31.*`、`::1`、`*.local` 一律拒绝。
- 20 秒超时，响应超过 200 KB 拒绝。不带任何凭证头。

## 不可逆操作的人工确认

扩展工具本身不会自动帮你把关，但有个代码层面的确认门（`approval.py`，参考包里的 `ApprovalGate`）：

- **交互模式**：调扩展工具前先把确切内容打印出来问你，输入 `y` 才执行，其他一律不执行，拒绝会记进审计日志（`status: declined`）。
- **`--message` / `--workflow` 模式**：默认不问（没人在终端前）；想问就把 `.env` 里的 `AGENT_CONFIRM_EXTRA_TOOLS` 改成 `1`。
- 确认门只管"执行前问一句"，不管"这件事该不该做"：对外发送、删除、购买、发布这类操作，事前还是要你自己先想清楚——Agent 先把要做的内容写出来问你，你点头了再让它调工具；或者别把这类操作包成工具，留在你手里做。

## 审计

每次工具调用都记进 `logs/audit.jsonl`（时间、会话、工具名、成功/失败）。定期看一眼，就知道 Agent 都干了什么。
