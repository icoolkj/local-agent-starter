# macOS 支持：定时与低权限运行

## 定时（launchd）

`launchd` 是 macOS 自带的调度器，对标 Muse 的 cron / Manus 的 ScheduleTask。

```bash
# 装一个定时任务：每 3600 秒跑一次
bash macos/install-schedule.sh morning 3600 "检查工作区并把新文件列出来"

# 查看
launchctl list | grep local-agent

# 删掉
bash macos/remove-schedule.sh morning
```

- 每次运行的输出在 `logs/schedule-<名字>.out.log`，报错在 `.err.log`。
- 定时任务用的是同一个 `.env`，所以**模型端必须处于可用状态**：用 Colab vLLM 的话，定时跑的时候 Colab 会话必须开着，否则那次运行会失败，错误写进 `.err.log`。商业 API 没有这个问题。
- 间隔最少 60 秒。不要用定时去"轮询等一个条件"——那是触发器（Trigger）的工作，定时只适合"到点就做"的事。

## 低权限账户运行

默认 Agent 以你的账户跑，能读你账户能读的一切。想收紧，用一个专用低权限账户：

```bash
bash macos/create-agent-user.sh    # 创建 localagent 用户，把项目目录交给他（会先问你确认）
bash macos/run-as-agent.sh --message "列出工作区中的文件"   # 以 localagent 身份跑
bash macos/restore-ownership.sh    # 撤销：把目录还给你
```

- `create-agent-user.sh` 会先征得你同意再改权限；权限是 770/660，你的账户通过 `staff` 组保留完整读写。
- `localagent` 没有密码、不能登录，只用来跑 Agent。
- 注意：加固后我（Muse）同步文件到这个项目仍然能写，因为组权限保留了写；如果以后同步失败，先跑 `restore-ownership.sh`，同步完再重建。
- 这不是虚拟机级的沙箱：低权限账户防的是"Agent 误操作你账户里的其他东西"，防不住"模型输出本身有恶意"。真正的边界永远是工作区隔离 + 白名单 + 审计日志，见 `docs/SANDBOX.md`。
