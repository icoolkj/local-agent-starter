"""Orchestration: plan -> dispatch (parallel) -> verify -> rework.

Mirrors the method used for the E01 short drama: split the work into
items, run independent items in parallel, verify each result against its
own checks, and rework failures with the failure notes attached.

Rules (same spirit as the drama shot tracker):
- MAX_ATTEMPTS = 3 per item. Three failures on the same item means the
  item has hit a capability boundary: stop, mark it blocked, and report
  it. Do not keep burning model calls on it.
- Verification is done by the same model judging its own result against
  the item's checks. That is a floor, not a verdict: the model can miss
  what a human eye would catch. The report always shows the failed
  checks and the answer excerpt so a human can re-judge.
- Items run in a bounded thread pool (AGENT_MAX_WORKERS, default 3).
  The model endpoint must handle that many concurrent calls.

Plan file (JSON):
    {"name": "example", "items": [
      {"id": "A", "task": "List the workspace files and summarise README.md",
       "checks": ["README.md is mentioned", "every file is listed"]},
      {"id": "B", "task": "...", "checks": ["..."]}
    ]}
"""
import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .agent import run as run_agent
from .api import chat
from .audit import log_event

MAX_ATTEMPTS = 3

VERIFY_SYSTEM = (
    'You are a strict verifier. Judge ONLY the result text below against '
    'the listed checks. Reply with JSON only, no other text: '
    '{"checks": [{"name": "<check>", "pass": true/false, "reason": "<one line>"}]}. '
    'Mark a check failed when the result does not clearly show it.'
)


def load_plan(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    items = data.get('items') or []
    if not items:
        raise ValueError('plan has no items')
    for item in items:
        if not str(item.get('task') or '').strip():
            raise ValueError(f"plan item {item.get('id', '?')} has no task")
        item['checks'] = list(item.get('checks') or [])
        item['id'] = str(item.get('id') or uuid.uuid4().hex[:8])
    return {'name': str(data.get('name') or 'workflow'), 'items': items}


def verify_result(cfg, item, result_text):
    """Return (passed, failures). failures is a list of 'check: reason'."""
    checks = item['checks'] or ['任务按要求完成']
    user_text = (
        'Checks:\n' + '\n'.join(f'- {c}' for c in checks) +
        '\n\nResult:\n' + (result_text or '(empty)'))
    try:
        msg = chat(cfg, [
            {'role': 'system', 'content': VERIFY_SYSTEM},
            {'role': 'user', 'content': user_text},
        ], tools=None)
        raw = msg.get('content') or ''
        start, end = raw.find('{'), raw.rfind('}')
        parsed = json.loads(raw[start:end + 1])
        failures = []
        for entry in parsed.get('checks') or []:
            if not entry.get('pass'):
                failures.append(f"{entry.get('name', '?')}: {entry.get('reason', '')}")
        if not failures:
            return True, []
        return False, failures
    except Exception as e:
        return False, [f'verifier error: {e}']


def run_item(cfg, item):
    """Run one item with rework. Returns a result dict."""
    failures = []
    answer = ''
    attempts = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        attempts = attempt
        task = item['task']
        if failures:
            task += '\n\n上一次尝试未通过校验，请针对性修正：\n' + '\n'.join(f'- {f}' for f in failures)
        try:
            _, answer = run_agent(task, cfg, record_memory=False)
        except Exception as e:
            answer = ''
            failures = [f'run error: {e}']
            continue
        passed, failures = verify_result(cfg, item, answer)
        if passed:
            return {'id': item['id'], 'task': item['task'], 'status': 'passed',
                    'attempts': attempts, 'failures': [], 'answer': answer}
    return {'id': item['id'], 'task': item['task'], 'status': 'blocked',
            'attempts': attempts, 'failures': failures, 'answer': answer}


def run_plan(plan_path, cfg):
    """Run a whole plan file. Returns (run_id, report dict)."""
    plan = load_plan(plan_path)
    run_id = uuid.uuid4().hex[:8]
    outdir = cfg['workspace'] / 'runs' / run_id
    outdir.mkdir(parents=True, exist_ok=True)
    workers = max(1, int(cfg.get('max_workers') or 1))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_item, cfg, item) for item in plan['items']]
        results = [f.result() for f in futures]
    passed = sum(1 for r in results if r['status'] == 'passed')
    report = {
        'run_id': run_id, 'name': plan['name'],
        'time': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'passed': passed, 'blocked': len(results) - passed,
        'items': results,
    }
    (outdir / 'report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = [f"# Workflow report: {plan['name']}", f"Run: {run_id}  通过 {passed}/{len(results)}", '']
    for r in results:
        icon = '通过' if r['status'] == 'passed' else '未通过'
        lines.append(f"## {r['id']} — {icon}（{r['attempts']} 次尝试）")
        if r['failures']:
            lines.extend(f"- 未通过：{f}" for f in r['failures'])
        excerpt = ' '.join((r['answer'] or '').split())[:300]
        lines.append(f"结果摘要：{excerpt}")
        lines.append('')
    (outdir / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    log_event(cfg['audit'], 'workflow', run_id=run_id, name=plan['name'],
              passed=passed, blocked=len(results) - passed)
    return run_id, report
