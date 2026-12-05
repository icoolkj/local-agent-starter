import json
from pathlib import Path
from .security import confined_path
from .skills import load_skills
from .tools_extra import dispatch_extra, extra_schemas

def tool_schemas(cfg=None):
    schemas = [
      {'type':'function','function':{'name':'list_workspace_files','description':'List files in the allowed workspace only.','parameters':{'type':'object','properties':{'subdir':{'type':'string','description':'Relative subdirectory, default empty'}},'required':[]}}},
      {'type':'function','function':{'name':'read_workspace_text','description':'Read a UTF-8 text file in the allowed workspace only.','parameters':{'type':'object','properties':{'path':{'type':'string','description':'Relative file path'}},'required':['path']}}},
      {'type':'function','function':{'name':'list_skills','description':'List locally installed skill names and descriptions.','parameters':{'type':'object','properties':{},'required':[]}}}
    ]
    if cfg and cfg.get('enable_extra_tools'):
        schemas = schemas + extra_schemas()
    return schemas

def dispatch(name,args,cfg):
    if name=='list_workspace_files':
        p=confined_path(cfg['workspace'],args.get('subdir',''));
        if not p.is_dir(): raise ValueError('not a directory')
        return json.dumps([{'name':x.name,'type':'dir' if x.is_dir() else 'file'} for x in sorted(p.iterdir())[:300]],ensure_ascii=False)
    if name=='read_workspace_text':
        p=confined_path(cfg['workspace'],args.get('path',''))
        if not p.is_file(): raise ValueError('file not found')
        if p.stat().st_size>1_000_000: raise ValueError('file exceeds 1 MB read limit')
        return p.read_text(encoding='utf-8')[:50000]
    if name=='list_skills':
        return json.dumps([{'name':s['name'],'description':s['description']} for s in load_skills(cfg['skills'])],ensure_ascii=False)
    if name in ('run_shell', 'write_workspace_text', 'web_fetch'):
        if not cfg.get('enable_extra_tools'):
            raise ValueError('extra tools are disabled; set AGENT_ENABLE_EXTRA_TOOLS=1')
        return dispatch_extra(name, args, cfg)
    raise ValueError('tool not allowed')
