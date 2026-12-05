import sqlite3
from pathlib import Path

class Store:
    def __init__(self,path:Path):
        path.parent.mkdir(parents=True,exist_ok=True); self.path=path
        with self.connect() as c:
            c.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, session TEXT NOT NULL, role TEXT NOT NULL, content TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
            c.execute('PRAGMA journal_mode=WAL')
    def connect(self): return sqlite3.connect(self.path)
    def add(self,session,role,content):
        with self.connect() as c:c.execute('INSERT INTO messages(session,role,content) VALUES(?,?,?)',(session,role,content))
    def get(self,session,limit=30):
        with self.connect() as c: rows=c.execute('SELECT role,content FROM messages WHERE session=? ORDER BY id DESC LIMIT ?',(session,limit)).fetchall()
        return [{'role':r,'content':v} for r,v in reversed(rows)]
