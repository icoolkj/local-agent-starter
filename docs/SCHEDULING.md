# 定时：launchd

macOS 自带调度器，对标 Muse 的 cron / Manus 的 ScheduleTask。脚本在 `macos/`，说明也在 `macos/README.md`。

```bash
bash macos/install-schedule.sh morning 3600 "检查工作区并把新文件列出来"
launchctl list | grep local-agent
bash macos/remove-schedule.sh morning
```

## 规则

- 间隔最少 60 秒；名字只能用字母、数字、`-`、`_`。
- 每次运行的输出在 `logs/schedule-<名字>.out.log`，报错在 `.err.log`；审计日志 `logs/audit.jsonl` 里也会记一条。
- 定时任务用同一个 `.env`，模型端必须可用：Colab vLLM 的话，跑的时候会话必须开着，否则那次失败、错误进 `.err.log`；商业 API 没这个问题。
- 定时只适合"到点就做"的事。不要用定时轮询等条件——那是触发器（Trigger）的活，本地 Agent 没有触发器；真要盯条件，写个脚本让定时任务去跑脚本、只在条件满足时才调模型。

## 排查

- 任务没跑：先看 `.err.log`，再 `launchctl list | grep local-agent` 确认还在不在。
- 改了 `.env` 或消息内容：删掉重装（`remove` 再 `install`），改 plist 不会自动生效。
- 换了项目路径：重装，plist 里写的是绝对路径。
