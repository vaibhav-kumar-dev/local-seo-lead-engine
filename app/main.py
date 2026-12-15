"""FastAPI app: the API n8n and the dashboard talk to.

Run:  uvicorn app.main:app --reload   then open http://127.0.0.1:8000
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .pipeline.audit import Finding
from .pipeline.draft import is_grounded
from .pipeline.guard import can_send
from .pipeline.runner import run_pipeline
from .reports import client_reports
from .store import Store

ROOT = Path(__file__).resolve().parents[1]
DAILY_CAP = 40

app = FastAPI(title="Streetlevel lead engine (demo)", version="1.0.0")
store = Store()


def places() -> list[dict]:
    return json.loads((ROOT / "data" / "sample_places.json").read_text())


@app.on_event("startup")
def seed() -> None:
    run_pipeline(store, places(), flaky={"p05"})


def board() -> dict:
    cols = {k: [] for k in ("audited", "pending", "sent", "replied", "client")}
    for p in store.prospects():
        if p["status"] in cols:
            cols[p["status"]].append({
                "id": p["id"], "name": p["name"], "trade": p["trade"], "city": p["city"],
                "state": p["state"], "rank": p["rank"], "gaps": p["gaps"], "blocked": p.get("blocked"),
                "reply": p.get("reply"), "billing": p.get("billing"),
            })
    for v in cols.values():
        v.sort(key=lambda c: -c["rank"]["opportunity"])
    return cols


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/board")
def get_board():
    return board()


@app.get("/api/prospects/{pid}")
def get_prospect(pid: str):
    p = store.prospect(pid)
    if not p:
        raise HTTPException(404, "No such prospect")
    return {**p, "draft": store.draft(f"d-{pid}")}


@app.get("/api/approvals")
def approvals():
    return store.drafts("pending")


class DraftEdit(BaseModel):
    subject: str
    body: str


@app.put("/api/approvals/{did}")
def edit_draft(did: str, edit: DraftEdit):
    d = store.draft(did)
    if not d:
        raise HTTPException(404, "No such draft")
    p = store.prospect(d["prospect_id"])
    findings = [Finding(**f) for f in p["findings"]]
    if not is_grounded(edit.body, findings, p):
        raise HTTPException(422, "The email quotes a number the audit never saw")
    d.update(subject=edit.subject, body=edit.body, edited=True)
    store.save_draft(d)
    return d


@app.post("/api/approvals/{did}/approve")
def approve(did: str):
    d = store.draft(did)
    if not d or d["status"] != "pending":
        raise HTTPException(409, "Draft is not waiting for approval")
    d["status"] = "approved"
    d["approved_at"] = datetime.now(timezone.utc).isoformat()
    p = store.prospect(d["prospect_id"])
    hour = (datetime.now(timezone.utc).hour + p["tz_offset"]) % 24
    sent_today = len(store.drafts("sent"))
    verdict = can_send(d, sent_today=sent_today, daily_cap=DAILY_CAP, local_hour=hour)
    d["send_check"] = verdict.reason
    store.save_draft(d)
    return d


@app.post("/api/approvals/{did}/skip")
def skip(did: str):
    d = store.draft(did)
    if not d:
        raise HTTPException(404, "No such draft")
    d["status"] = "skipped"
    store.save_draft(d)
    return d


@app.get("/api/outbox")
def outbox():
    """Approved drafts that pass every send rule right now (n8n polls this)."""
    ready, sent_today = [], len(store.drafts("sent"))
    for d in store.drafts("approved"):
        p = store.prospect(d["prospect_id"])
        hour = (datetime.now(timezone.utc).hour + p["tz_offset"]) % 24
        if can_send(d, sent_today=sent_today + len(ready), daily_cap=DAILY_CAP, local_hour=hour).ok:
            ready.append({"id": d["id"], "to": p["owner"]["email"], "subject": d["subject"], "body": d["body"]})
    return ready


@app.post("/api/approvals/{did}/sent")
def mark_sent(did: str):
    d = store.draft(did)
    if not d or d["status"] != "approved":
        raise HTTPException(409, "Only approved drafts can be marked as sent")
    d["status"] = "sent"
    d["sent_at"] = datetime.now(timezone.utc).isoformat()
    store.save_draft(d)
    p = store.prospect(d["prospect_id"])
    p["status"] = "sent"
    store.save_prospect(p)
    return d


@app.post("/api/runs")
def new_run():
    return run_pipeline(store, places(), flaky={"p05"})


@app.get("/api/runs/latest")
def latest_run():
    return store.latest_run()


@app.get("/api/clients")
def clients():
    return client_reports(store.prospects())


@app.get("/n8n/lead-engine.workflow.json")
def workflow():
    return FileResponse(ROOT / "n8n" / "lead-engine.workflow.json")


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
