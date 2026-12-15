"""Builds docs/ for GitHub Pages: the dashboard plus a data.json snapshot.

The live app reads /api/*. The static copy reads data.json and keeps
approve/skip/edit clicks in the browser only.
"""
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.main import board, store  # noqa: E402
from app.pipeline.runner import run_pipeline  # noqa: E402
from app.reports import client_reports  # noqa: E402

places = json.loads((ROOT / "data" / "sample_places.json").read_text())
when = datetime(2026, 12, 15, 11, 0, tzinfo=timezone.utc)
run = run_pipeline(store, places, flaky={"p05"}, now=when)

snapshot = {
    "board": board(),
    "prospects": {p["id"]: {**p, "draft": store.draft(f"d-{p['id']}")} for p in store.prospects()},
    "approvals": store.drafts("pending"),
    "run": run,
    "clients": client_reports(store.prospects()),
    "n8n": json.loads((ROOT / "n8n" / "lead-engine.workflow.json").read_text()),
}

docs = ROOT / "docs"
if docs.exists():
    shutil.rmtree(docs)
shutil.copytree(ROOT / "web", docs)
shutil.copytree(ROOT / "n8n", docs / "n8n")
(docs / "data.json").write_text(json.dumps(snapshot, indent=1))
print("docs/ ready:", sorted(p.name for p in docs.iterdir()))
