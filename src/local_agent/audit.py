import json, time
from pathlib import Path

def log_event(path: Path, event: str, **fields):
    path.parent.mkdir(parents=True,exist_ok=True)
    record={'time':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'event':event,**fields}
    with path.open('a',encoding='utf-8') as f: f.write(json.dumps(record,ensure_ascii=False)+'\n')
