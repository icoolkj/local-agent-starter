import os
from pathlib import Path

def load_dotenv(path=Path('.env')):
    if not path.exists(): return
    for line in path.read_text(encoding='utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith('#') or '=' not in line: continue
        k,v=line.split('=',1); os.environ.setdefault(k.strip(),v.strip().strip('"\'"'))

def get_config():
    load_dotenv()
    return {
      'base_url':os.getenv('API_BASE_URL','https://api.openai.com').rstrip('/'),
      'api_key':os.getenv('API_KEY',''), 'model':os.getenv('MODEL',''),
      'workspace':Path(os.getenv('AGENT_WORKSPACE','./workspace')).resolve(),
      'skills':Path(os.getenv('AGENT_SKILLS','./skills')).resolve(),
      'db':Path(os.getenv('AGENT_DB','./data/agent.sqlite3')).resolve(),
      'audit':Path(os.getenv('AGENT_AUDIT_LOG','./logs/audit.jsonl')).resolve(),
      'max_tool_rounds':int(os.getenv('AGENT_MAX_TOOL_ROUNDS','5')),'timeout':int(os.getenv('AGENT_TIMEOUT_SECONDS','60')),
      'max_workers':int(os.getenv('AGENT_MAX_WORKERS','3')),
      'confirm_extra_tools':os.getenv('AGENT_CONFIRM_EXTRA_TOOLS','0') == '1',
      'enable_extra_tools':os.getenv('AGENT_ENABLE_EXTRA_TOOLS','0') == '1'
    }
