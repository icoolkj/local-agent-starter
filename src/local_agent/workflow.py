"""Orchestration: plan -> dispatch (parallel waves) -> verify -> rework.

Mirrors the method used for the E01 short drama: split the work into
items, run independent items in parallel, verify each result against its
own checks, and rework failures with the failure notes attached.

Two additions from the three-layers reference pack:
- depends_on: an item runs only after its dependencies passed. A wave
  is the set of items whose dependencies are all passed; dependent items
  wait for later waves. Dependency cycles are rejected when the plan is
  loaded. An item whose dependency is blocked never runs and is marked
  blocked with the reason.
- Task state machine (task_state.py): the run's status is persisted in
  SQLite (queued -> planned -> running -> verifying -> rework ->
  completed/failed) with every transition recorded as an event, so a
  crashed or interrupted run leaves a readable status behind.

Rules (same spirit as the drama shot tracker):
- MAX_ATTEMPTS = 3 per item. Three failures on the same item means the
  item has hit a capability boundary: stop, mark it blocked, and report
  it. Do not keep burning model calls on it.
- Verification is done by the same model judging its own result against
  the item's checks. That is a floor, not a verdict: the model can miss
  what a human eye would catch. The report always shows the failed
  checks and the answer excerpt so a human can re-judge.
- Items in one wave run in a bounded thread pool (AGENT_MAX_WORKERS,
  default 3). The model endpoint must handle that many concurrent calls.

Plan file (JSON):
    {"name": "example", "items": [
      {"id": "A", "task": "List the workspace files and summarise README.md",
       "checks": ["README.md is mentioned", "every file is listed"]},
      {"id": "B", "task": "Summarise the file list from A",
       "checks": ["mentions README.md"], "depends_on": ["A"]}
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
from .task_state import Status, TaskState

MAX_ATTEMPTS = 3

VERIFY_SYSTEM = (
    'You are a strict verifier. Judge ONLY the result text below against '
    'the listed checks. Reply with JSON only, no other text: '
    '{"checks": [{"name": "<check>", "pass": true/false, "reason": "<one line>"}]}. '
    'Mark a check failed when the result does not clearly show it.'
)


def _check_cycles(items):
    """Kahn's algorithm; raises ValueError when a dependency cycle exists."""
    ids = {i['id'] for i in items}
    indegree = {i['id']: 0 for i in items}
    dependents = {i['id']: [] for i in items}
    for item in items:
        for dep in item['depends_on']:
            indegree[item['id']] += 1
            dependents[dep].append(item['id'])
    queue = [i for i, d in indegree.items() if d == 0]
    seen = 0
    while queue:
        node = queue.pop()
        seen += 1
        for nxt in dependents[node]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    if seen != len(ids):
        raise ValueError('dependency cycle in plan')


def load_plan(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    items = data.get('items') or []
    if not items:
        raise ValueError('plan has no items')
    seen = set()
    for item in items:
        if not str(item.get('task') or '').strip():
            raise ValueError(f"plan item {item.get('id', '?')} has no task")
        item['id'] = str(item.get('id') or uuid.uuid4().hex[:8])
        if item['id'] in seen:
            raise ValueError(f"duplicate plan item id: {item['id']}")
        seen.add(item['id'])
        item['checks'] = list(item.get('checks') or [])
        item['depends_on'] = list(item.get('depends_on') or [])
    ids = {i['id'] for i in items}
    for item in items:
        for dep in item['depends_on']:
            if dep not in ids:
                raise ValueError(f"plan item {item['id']} depends on unknown item {dep}")
            if dep == item['id']:
                raise ValueError(f"plan item {item['id']} depends on itself")
    _check_cycles(items)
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


def _run_agent(cfg, item, failures):
    """One agent run for one item. Returns (answer, agent_failures)."""
    task = item['task']
    if failures:
        task += '\n\n上一次尝试未通过校验，请针对性修正：\n' + '\n'.join(f'- {f}' for f in failures)
    try:
        _, answer = run_agent(task, cfg, record_memory=False)
        return answer, []
    except Exception as e:
        return '', [f'run error: {e}']


def _make_result(item, status, attempts, failures, answer):
    return {'id': item['id'], 'task': item['task'], 'depends_on': item['depends_on'],
            'status': status, 'attempts': attempts,
            'failures': failures, 'answer': answer}


def run_plan(plan_path, cfg):
    """Run a whole plan file. Returns (run_id, report dict)."""
    plan = load_plan(plan_path)
    run_id = uuid.uuid4().hex[:8]
    outdir = cfg['workspace'] / 'runs' / run_id
    outdir.mkdir(parents=True, exist_ok=True)
    state = TaskState(cfg['db'])
    state.create(run_id, plan['name'])
    state.transition(run_id, Status.PLANNED, {'steps': [i['id'] for i in plan['items']]})
    workers = max(1, int(cfg.get('max_workers') or 1))
    results = {}
    attempts = {i['id']: 0 for i in plan['items']}
    pending = {i['id']: i for i in plan['items']}
    status = Status.COMPLETED
    reason = ''
    try:
        while pending:
            # Items whose dependency is blocked never run.
            dep_blocked = [i for i in pending.values()
                           if any(d in results and results[d]['status'] == 'blocked'
                                  for d in i['depends_on'])]
            for item in dep_blocked:
                bad = [d for d in item['depends_on'] if results[d]['status'] == 'blocked']
                results[item['id']] = _make_result(
                    item, 'blocked', 0, [f"dependency failed: {', '.join(bad)}"], '')
                del pending[item['id']]
            if not pending:
                break
            ready = [i for i in pending.values()
                     if all(d in results and results[d]['status'] == 'passed'
                            for d in i['depends_on'])]
            if not ready:
                # Cycles are rejected at load, so this is a bug, not a plan error.
                raise RuntimeError('dependency deadlock: no ready items but pending remain')
            # One wave: dispatch the ready batch in parallel, then verify it.
            state.transition(run_id, Status.RUNNING, {'dispatch': [i['id'] for i in ready]})
            answers = {}
            agent_failures = {}
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = {}
                for item in ready:
                    attempts[item['id']] += 1
                    prev = results.get(item['id'], {}).get('failures', [])
                    futs[item['id']] = pool.submit(_run_agent, cfg, item, prev)
                for item in ready:
                    answers[item['id']], agent_failures[item['id']] = futs[item['id']].result()
            state.transition(run_id, Status.VERIFYING, {'batch': [i['id'] for i in ready]})
            current = {}
            for item in ready:
                if agent_failures[item['id']]:
                    current[item['id']] = ('', False, agent_failures[item['id']])
                else:
                    passed, failures = verify_result(cfg, item, answers[item['id']])
                    current[item['id']] = (answers[item['id']], passed, failures)
            # Rework loop for this wave.
            while True:
                failed = [i for i in ready if not current[i['id']][1]]
                exhausted = [i for i in failed if attempts[i['id']] >= MAX_ATTEMPTS]
                for item in exhausted:
                    answer, _, failures = current[item['id']]
                    results[item['id']] = _make_result(item, 'blocked', attempts[item['id']], failures, answer)
                    del pending[item['id']]
                retry = [i for i in failed if i not in exhausted]
                if not retry:
                    for item in ready:
                        if item['id'] not in results:
                            answer, _, failures = current[item['id']]
                            results[item['id']] = _make_result(item, 'passed', attempts[item['id']], [], answer)
                            del pending[item['id']]
                    break
                state.transition(run_id, Status.REWORK, {'failed': [i['id'] for i in retry]})
                state.transition(run_id, Status.RUNNING, {'dispatch': [i['id'] for i in retry]})
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futs = {}
                    for item in retry:
                        attempts[item['id']] += 1
                        futs[item['id']] = pool.submit(
                            _run_agent, cfg, item, current[item['id']][2])
                    for item in retry:
                        answers[item['id']], agent_failures[item['id']] = futs[item['id']].result()
                state.transition(run_id, Status.VERIFYING, {'batch': [i['id'] for i in retry]})
                for item in retry:
                    if agent_failures[item['id']]:
                        current[item['id']] = ('', False, agent_failures[item['id']])
                    else:
                        passed, failures = verify_result(cfg, item, answers[item['id']])
                        current[item['id']] = (answers[item['id']], passed, failures)
    except Exception as e:
        status = Status.FAILED
        reason = str(e)
        for item in list(pending.values()):
            results[item['id']] = _make_result(item, 'blocked', attempts[item['id']],
                                               [f'workflow error: {e}'], '')
        try:
            state.transition(run_id, Status.FAILED, {'reason': reason})
        except ValueError:
            pass
    passed = sum(1 for r in results.values() if r['status'] == 'passed')
    report = {
        'run_id': run_id, 'name': plan['name'],
        'time': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'status': status, 'reason': reason,
        'passed': passed, 'blocked': len(results) - passed,
        'items': [results[i['id']] for i in plan['items']],
    }
    (outdir / 'report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = [f"# Workflow report: {plan['name']}",
             f"Run: {run_id}  通过 {passed}/{len(results)}", '']
    for r in report['items']:
        icon = '通过' if r['status'] == 'passed' else '未通过'
        lines.append(f"## {r['id']} — {icon}（{r['attempts']} 次尝试）")
        if r['depends_on']:
            lines.append(f"依赖：{', '.join(r['depends_on'])}")
        if r['failures']:
            lines.extend(f"- 未通过：{f}" for f in r['failures'])
        excerpt = ' '.join((r['answer'] or '').split())[:300]
        lines.append(f"结果摘要：{excerpt}")
        lines.append('')
    (outdir / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    if status == Status.COMPLETED:
        state.transition(run_id, Status.COMPLETED, {'steps': len(results)})
    log_event(cfg['audit'], 'workflow', run_id=run_id, name=plan['name'],
              passed=passed, blocked=len(results) - passed)
    return run_id, report
