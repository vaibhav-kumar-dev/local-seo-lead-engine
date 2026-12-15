# Streetlevel lead engine

A local SEO agency tool that finds local service businesses, audits their Google Business Profile and website, writes outreach emails that wait for the owner's approval, and sends monthly reports to paying clients.

**Live demo:** https://vaibhav-kumar-dev.github.io/local-seo-lead-engine/

> Demo with made-up data. Every business, person, phone number and domain is invented. Domains use the reserved `.example` ending and phone numbers use the 555-01xx range.

![Board](screenshots/board.png)

## What it does

| Step | What happens |
| --- | --- |
| Discover | Pulls local businesses by trade and city, then drops duplicate listings and chain locations |
| Verify | Reads the result of the agency's existing email check and skips risky or invalid emails |
| Audit | Runs 17 checks (9 on the Google profile, 8 on the website). Every finding keeps the exact value it saw |
| Rank | Scores health out of 100 and sorts prospects by how much there is to fix |
| Draft | Writes the first email only from audit findings. An optional Claude writer is used when an API key is set, and its draft is thrown away if it quotes a number the audit never saw |
| Approve | The owner approves, edits or skips each draft. Nothing is sent without approval |
| Send | n8n sends approved emails every 15 minutes, at most 40 a day, only 8am to 6pm in the prospect's time zone |
| Report | Monthly client report: calls, direction requests, website clicks and map-pack positions, with Stripe billing status |

![Audit drawer](screenshots/audit.png)

## Stack

- **Backend:** Python 3.11+, FastAPI, SQLite, pytest
- **Automation:** n8n workflow, importable from [`n8n/lead-engine.workflow.json`](n8n/lead-engine.workflow.json)
- **AI (optional):** Claude API writer with a grounding check on every number
- **Dashboard:** plain HTML, CSS and JavaScript, no build step

![Approvals](screenshots/approvals.png)

## Run it

```bash
pip install -r requirements.txt
python scripts/make_sample_data.py      # writes data/sample_places.json
uvicorn app.main:app --reload           # open http://127.0.0.1:8000
pytest                                  # 12 tests
```

`python scripts/export_static.py` builds the GitHub Pages copy in `docs/`. That copy reads a `data.json` snapshot and keeps your approve, edit and skip clicks in the browser only.

## API

| Method | Path | Use |
| --- | --- | --- |
| POST | `/api/runs` | Run the whole pipeline (n8n calls this on a schedule) |
| GET | `/api/runs/latest` | Run log with retries and skipped records |
| GET | `/api/board` | Prospects grouped by stage |
| GET | `/api/prospects/{id}` | Full audit, competitors and draft |
| GET | `/api/approvals` | Drafts waiting for approval |
| PUT | `/api/approvals/{id}` | Edit a draft (rejected if it adds numbers the audit never saw) |
| POST | `/api/approvals/{id}/approve` | Approve a draft |
| POST | `/api/approvals/{id}/skip` | Skip a draft |
| GET | `/api/outbox` | Approved emails that pass every send rule right now |
| POST | `/api/approvals/{id}/sent` | Mark an email as sent |
| GET | `/api/clients` | Monthly client report data |

## Layout

```
app/
  main.py            FastAPI routes
  store.py           SQLite store
  retry.py           retry with backoff and run log
  reports.py         client report data
  pipeline/
    audit.py         17 checks with evidence
    score.py         health score and lead tier
    draft.py         template and Claude writers, grounding check
    guard.py         outreach and send rules
    runner.py        the daily run
n8n/                 importable workflow
web/                 dashboard
tests/               pytest
```

![Client reports](screenshots/clients.png)

![Run log and n8n workflow](screenshots/runlog.png)

Built by Vaibhav Kumar.
