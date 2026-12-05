# 沙箱：三级加固

Agent 的"沙箱"不是一个开关，是三层，越往上越严，代价也越大。

## 第 1 级：工作区隔离 + 白名单 + 审计（已有，默认）

- 所有文件工具只能碰 `workspace/`，`../` 逃不出去（`confined_path`）。
- shell 只放行白名单里的只读命令，禁拼串、禁管道、禁 sudo、禁删改。
- 写文件禁 `.env` 和一切凭证文件。
- 每次工具调用都记进 `logs/audit.jsonl`。

**防什么**：模型一时糊涂调错工具、路径写错、把机密写进日志。**防不住**：模型输出本身有恶意——第 1 级假设模型是"会犯错的自己人"，不是"敌人"。

## 第 2 级：低权限账户跑（macos/ 脚本）

```bash
bash macos/create-agent-user.sh    # 创建 localagent 用户，把项目目录交给他（先问你确认）
bash macos/run-as-agent.sh --message "..."   # 以 localagent 身份跑
bash macos/restore-ownership.sh    # 撤销
```

- Agent 以 `localagent` 身份跑，读不到你账户主目录里的其他东西。
- 权限 770/660，你的账户通过 `staff` 组保留完整读写；加固后我同步文件到这个项目仍然能写。
- `localagent` 没有密码、不能登录。

**防什么**：Agent 误操作你账户里的其他文件。**防不住**：模型输出有恶意、或 `localagent` 能读到的东西（比如 `.env`，Agent 本来就要读它）。

## 第 3 级：真正的隔离（路线图，不含）

- macOS `sandbox-exec` profile：给进程画更细的圈（禁网络、禁指定目录）。能写，但 profile 写错会把 Agent 直接卡死，调起来费时间。
- 虚拟机 / 容器里跑 Agent：和 Muse 的 Linux 虚拟机同一思路，隔离最彻底，代价是多一台机器要维护。

**先用第 1 级 + 按需开第 2 级**。第 3 级等 Agent 开始碰敏感操作（对外发消息、动钱、动你的其他项目）时再上。
