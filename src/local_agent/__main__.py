import argparse
from .config import get_config
from .agent import run
from .workflow import run_plan

def main():
    p=argparse.ArgumentParser(description='Safety-bounded local Agent starter')
    p.add_argument('--message',help='Run one prompt; omit for interactive mode')
    p.add_argument('--workflow',help='Run a plan JSON file (plan -> parallel dispatch -> verify -> rework)')
    p.add_argument('--status',help='Show a workflow run status by run id')
    p.add_argument('--session',help='Resume a session ID')
    a=p.parse_args(); cfg=get_config()
    cfg['workspace'].mkdir(parents=True,exist_ok=True); cfg['skills'].mkdir(parents=True,exist_ok=True)
    if a.status:
        from .task_state import TaskState
        ts=TaskState(cfg['db'])
        print(f"Run {a.status}: {ts.status(a.status)}")
        for e in ts.events(a.status):
            p=e['payload']; print(f"  {p['from']} -> {p['to']}  {p.get('detail') or ''}")
        return
    if a.workflow:
        run_id,report=run_plan(a.workflow,cfg)
        print(f"Workflow {report['name']}: {report['passed']}/{report['passed']+report['blocked']} passed")
        for r in report['items']:
            print(f"  {r['id']}: {r['status']} ({r['attempts']} attempts)")
        print(f"Report: {cfg['workspace']}/runs/{run_id}/report.md")
        return
    if a.message:
        sid,out=run(a.message,cfg,a.session); print(out); print(f'\nSession: {sid}')
    else:
        sid=a.session
        cfg['confirm_extra_tools']=True  # interactive: a human is present to approve extra tools
        print('Local Agent. Type /quit to exit. Workspace:',cfg['workspace'])
        while True:
            try: text=input('\nYou> ').strip()
            except (EOFError,KeyboardInterrupt): break
            if text in ('/quit','/exit'): break
            if not text: continue
            sid,out=run(text,cfg,sid); print('\nAgent> '+out); print('Session:',sid)
if __name__=='__main__': main()
