"""Durable replay state. SQLite is authoritative; JSONL is an audit export."""
import hashlib
import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

def utc():
    return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')

def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)

class ReplayState:
    def __init__(self, settings):
        self.root = settings.evidence
        self.root.mkdir(parents=True, exist_ok=True)
        scope = hashlib.sha256(encode([settings.roll_no,settings.session_id]).encode()).hexdigest()
        self.directory = self.root/'sessions'/scope
        self.directory.mkdir(parents=True, exist_ok=True)
        self.db = self.directory/'state.sqlite3'
        self.log_lock = threading.Lock()
        with self.connect() as c:
            c.executescript("""
              CREATE TABLE IF NOT EXISTS outbox (
                kind TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL,
                receipt TEXT, terminal INTEGER NOT NULL DEFAULT 0,
                attempts INTEGER NOT NULL DEFAULT 0, retry_at REAL NOT NULL DEFAULT 0,
                PRIMARY KEY(kind,id));
              CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS outcomes (event_id TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.db, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            with c:
                yield c
        finally:
            c.close()

    def get(self,key,default=None):
        with self.connect() as c:
            row=c.execute('SELECT value FROM kv WHERE key=?',(key,)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self,key,value):
        with self.connect() as c:
            c.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',(key,encode(value)))

    def enqueue(self,kind,key,payload):
        with self.connect() as c:
            c.execute('INSERT OR IGNORE INTO outbox(kind,id,payload) VALUES (?,?,?)',(kind,key,encode(payload)))
            row=c.execute('SELECT * FROM outbox WHERE kind=? AND id=?',(kind,key)).fetchone()
        if row['payload'] != encode(payload):
            raise ValueError('conflicting local payload')
        return dict(row)

    def row(self,kind,key):
        with self.connect() as c:
            row=c.execute('SELECT * FROM outbox WHERE kind=? AND id=?',(kind,key)).fetchone()
        return dict(row) if row else None

    def rows(self,kind,pending=False):
        sql='SELECT * FROM outbox WHERE kind=?'+(' AND receipt IS NULL AND terminal=0' if pending else '')+' ORDER BY rowid'
        with self.connect() as c:
            return [dict(r) for r in c.execute(sql,(kind,))]

    def attempted(self,kind,key,retry_at):
        with self.connect() as c:
            c.execute('UPDATE outbox SET attempts=attempts+1,retry_at=? WHERE kind=? AND id=?',(retry_at,kind,key))
            return c.execute('SELECT attempts FROM outbox WHERE kind=? AND id=?',(kind,key)).fetchone()[0]

    def result(self,kind,key,receipt=None,terminal=False,retry_at=0):
        with self.connect() as c:
            c.execute('UPDATE outbox SET receipt=COALESCE(?,receipt),terminal=?,retry_at=? WHERE kind=? AND id=?',
                      (encode(receipt) if receipt else None,int(terminal),retry_at,kind,key))

    def append(self,name,record):
        with self.log_lock:
            with (self.root/name).open('a',encoding='utf-8') as f:
                f.write(encode(record)+'\n')
                f.flush()
                os.fsync(f.fileno())

    def outcome(self,key,value):
        with self.connect() as c:
            c.execute('INSERT OR REPLACE INTO outcomes VALUES (?,?)',(key,encode(value)))

    def outcomes(self):
        with self.connect() as c:
            return [json.loads(r[0]) for r in c.execute('SELECT value FROM outcomes')]
