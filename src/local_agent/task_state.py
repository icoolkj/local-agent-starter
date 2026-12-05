"""Durable task state machine for workflow runs.

States (adapted from the three-layers reference pack):
    queued -> planned -> running -> verifying -> rework -> completed
                                                -> failed / cancelled
Every transition is written to the tasks table and to the events table
(an audit trail with detail). Illegal transitions raise ValueError, so a
bug cannot silently rewrite history. Stored in the same SQLite file as
sessions (separate tables); WAL mode is already enabled by Store.
"""
import json
import sqlite3
import time
import uuid
from pathlib import Path


class Status:
    QUEUED = 'queued'
    PLANNED = 'planned'
    RUNNING = 'running'
    VERIFYING = 'verifying'
    REWORK = 'rework'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'


ALLOWED = {
    Status.QUEUED: {Status.PLANNED, Status.CANCELLED},
    Status.PLANNED: {Status.RUNNING, Status.CANCELLED},
    Status.RUNNING: {Status.VERIFYING, Status.FAILED, Status.CANCELLED},
    Status.VERIFYING: {Status.RUNNING, Status.REWORK, Status.COMPLETED, Status.FAILED},
    Status.REWORK: {Status.RUNNING, Status.FAILED, Status.CANCELLED},
    Status.COMPLETED: set(),
    Status.FAILED: set(),
    Status.CANCELLED: set(),
}


class TaskState:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.db() as c:
            c.execute('CREATE TABLE IF NOT EXISTS tasks'
                      '(id TEXT PRIMARY KEY, name TEXT, status TEXT,'
                      ' created REAL, updated REAL)')
            c.execute('CREATE TABLE IF NOT EXISTS events'
                      '(id INTEGER PRIMARY KEY, task_id TEXT, kind TEXT,'
                      ' payload TEXT, at REAL)')
            c.execute('PRAGMA journal_mode=WAL')

    def db(self):
        return sqlite3.connect(self.path)

    def create(self, run_id, name):
        now = time.time()
        with self.db() as c:
            c.execute('INSERT INTO tasks VALUES(?,?,?,?,?)',
                      (run_id, name, Status.QUEUED, now, now))
        return run_id

    def status(self, run_id):
        with self.db() as c:
            row = c.execute('SELECT status FROM tasks WHERE id=?', (run_id,)).fetchone()
        if not row:
            raise KeyError(run_id)
        return row[0]

    def transition(self, run_id, new, detail=None):
        old = self.status(run_id)
        if new not in ALLOWED[old]:
            raise ValueError(f'illegal transition {old} -> {new}')
        now = time.time()
        with self.db() as c:
            c.execute('UPDATE tasks SET status=?, updated=? WHERE id=?',
                      (new, now, run_id))
            c.execute('INSERT INTO events(task_id, kind, payload, at) VALUES(?,?,?,?)',
                      (run_id, 'state', json.dumps(
                          {'from': old, 'to': new, 'detail': detail}), now))

    def events(self, run_id):
        with self.db() as c:
            rows = c.execute('SELECT kind, payload, at FROM events'
                             ' WHERE task_id=? ORDER BY id', (run_id,)).fetchall()
        return [{'kind': k, 'payload': json.loads(p), 'at': t} for k, p, t in rows]
