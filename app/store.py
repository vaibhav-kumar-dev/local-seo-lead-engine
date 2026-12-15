"""Tiny SQLite store. One table per record type, JSON payloads."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS prospects (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS drafts (id TEXT PRIMARY KEY, prospect_id TEXT NOT NULL,
    status TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS opt_outs (email TEXT PRIMARY KEY);
"""


class Store:
    def __init__(self, path: str | Path = ":memory:"):
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.executescript(SCHEMA)

    # prospects
    def save_prospect(self, p: dict) -> None:
        self.db.execute("INSERT OR REPLACE INTO prospects VALUES (?, ?)", (p["id"], json.dumps(p)))
        self.db.commit()

    def prospects(self) -> list[dict]:
        rows = self.db.execute("SELECT data FROM prospects ORDER BY id").fetchall()
        return [json.loads(r[0]) for r in rows]

    def prospect(self, pid: str) -> dict | None:
        row = self.db.execute("SELECT data FROM prospects WHERE id = ?", (pid,)).fetchone()
        return json.loads(row[0]) if row else None

    # drafts
    def save_draft(self, d: dict) -> None:
        self.db.execute("INSERT OR REPLACE INTO drafts VALUES (?, ?, ?, ?)",
                        (d["id"], d["prospect_id"], d["status"], json.dumps(d)))
        self.db.commit()

    def drafts(self, status: str | None = None) -> list[dict]:
        if status:
            rows = self.db.execute("SELECT data FROM drafts WHERE status = ? ORDER BY id", (status,))
        else:
            rows = self.db.execute("SELECT data FROM drafts ORDER BY id")
        return [json.loads(r[0]) for r in rows.fetchall()]

    def draft(self, did: str) -> dict | None:
        row = self.db.execute("SELECT data FROM drafts WHERE id = ?", (did,)).fetchone()
        return json.loads(row[0]) if row else None

    # runs and opt-outs
    def save_run(self, run: dict) -> int:
        cur = self.db.execute("INSERT INTO runs (data) VALUES (?)", (json.dumps(run),))
        self.db.commit()
        return cur.lastrowid

    def latest_run(self) -> dict | None:
        row = self.db.execute("SELECT data FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        return json.loads(row[0]) if row else None

    def opt_outs(self) -> set[str]:
        return {r[0] for r in self.db.execute("SELECT email FROM opt_outs").fetchall()}

    def add_opt_out(self, email: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO opt_outs VALUES (?)", (email,))
        self.db.commit()
