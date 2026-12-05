import json, urllib.request, urllib.error

def chat(cfg,messages,tools=None):
    if not cfg['api_key'] or not cfg['model']: raise RuntimeError('Set API_KEY and MODEL in .env')
    url=cfg['base_url']+'/v1/chat/completions'
    body={'model':cfg['model'],'messages':messages}
    if tools is not None:
        body['tools']=tools; body['tool_choice']='auto'
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+cfg['api_key'],'Content-Type':'application/json'},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=cfg['timeout']) as r: data=json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail=e.read(2000).decode('utf-8','replace'); raise RuntimeError(f'API HTTP {e.code}: {detail}') from e
    return data['choices'][0]['message']
