"""Cross-session memory: workspace/MEMORY.md.

Two parts, same file:
- Durable facts: hand-written by the user (top of the file; the agent
  never edits that section).
- Run records: appended automatically after each successful run (date,
  session, task, result excerpt, tools used). No secrets: the summary is
  built from the task text and the answer excerpt only, never from tool
  results or environment variables.
"""
import time
from pathlib import Path

MEMORY_NAME = 'MEMORY.md'
MAX_READ_CHARS = 4000
MAX_SUMMARY_CHARS = 500


def load_memory(workspace: Path) -> str:
    p = workspace / MEMORY_NAME
    try:
        text = p.read_text(encoding='utf-8')
    except OSError:
        return ''
    if len(text) > 100_000:
        return ''
    return text[:MAX_READ_CHARS]


def append_run_summary(workspace: Path, session: str, task: str, answer: str, tools_used) -> None:
    p = workspace / MEMORY_NAME
    stamp = time.strftime('%Y-%m-%d %H:%M', time.localtime())
    task_line = ' '.join((task or '').split())[:200]
    answer_line = ' '.join((answer or '').split())[:MAX_SUMMARY_CHARS]
    tools = ', '.join(sorted(set(tools_used))) or 'none'
    entry = (
        f"\n## {stamp} (session {session[:8]})\n"
        f"- 任务：{task_line}\n"
        f"- 结果：{answer_line}\n"
        f"- 工具：{tools}\n"
    )
    workspace.mkdir(parents=True, exist_ok=True)
    with p.open('a', encoding='utf-8') as f:
        f.write(entry)
