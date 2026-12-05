import re
from pathlib import Path

def parse_skill(path:Path):
    text=path.read_text(encoding='utf-8',errors='replace')
    m=re.match(r'\A---\s*\n(.*?)\n---\s*\n(.*)\Z',text,re.S)
    meta=m.group(1) if m else ''
    name=re.search(r'^name:\s*(.+)$',meta,re.M)
    desc=re.search(r'^description:\s*(.+)$',meta,re.M)
    return {'name':name.group(1).strip().strip('"\'') if name else path.parent.name,'description':desc.group(1).strip().strip('"\'') if desc else '', 'body':m.group(2) if m else text}

def load_skills(root:Path):
    out=[]
    if root.exists():
        for p in sorted(root.rglob('SKILL.md')):
            try: out.append(parse_skill(p))
            except OSError: pass
    return out

def select_skills(skills, query, limit=2):
    # Substring match (not whole-token match): the stock matcher tokenized a
    # whole Chinese query into one token, so it almost never matched. A query
    # token counts when it appears anywhere in the skill name/description.
    q=set(re.findall(r'[a-zA-Z0-9_\u4e00-\u9fff]+',query.lower()))
    scored=[]
    for s in skills:
        hay=(s['name']+' '+s['description']).lower()
        score=sum(1 for t in q if t in hay)
        if score: scored.append((score,s))
    return [s for _,s in sorted(scored,key=lambda x:x[0],reverse=True)[:limit]]
