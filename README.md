# VALAI

Prototype of **VALAI**, an agentic assistant for cyber patrolling and digital
intelligence, built for the Tamil Nadu Police Hackathon.

It reads a complaint file, finds the clues, investigates the websites in a real
browser, scores the risk with visible reasons, links websites run by the same
people and prepares the paperwork for an officer to approve.

Everything shown runs on **made-up complaints and dummy websites**.

## What works

| Step | What happens |
| --- | --- |
| Agent | For one complaint, picks the next step from the allowed actions and records why |
| Upload | CSV or XLSX in English, Tamil or Tanglish; phones, UPI IDs, links, accounts and handles are extracted |
| History | Matches with older complaints, sample police lists and look-alike names |
| Investigate | A guarded browser follows the site to its payment page, reads the UPI QR code and saves hashed screenshots |
| Score | Fixed rules; signs that could not be checked are shown and left out |
| Why? | Every step keeps its reason, proof and who decided, in a tamper-evident chain |
| Link | Two independent clues, one of them strong, are needed to link websites |
| Review | Officer verdicts; Today, Pending and Global lists |
| Notice | Draft Section 79(3)(b) document, only after verification; never sent |
| Monitor | "Check again" raises an alert when the payment ID or availability changes |
| Export | Consolidated records as Excel |
| Domain check | Live registration, certificate and address details of a real domain |

Not part of this prototype: chat, logins, phone view, scheduled monitoring,
deployment across machines.

## Setup (Windows PowerShell)

Needs Python 3.12 or newer and Node.js 22 or newer.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium
npm --prefix frontend install
npm --prefix frontend run build
```

## Run

```powershell
.venv\Scripts\python run.py
```

Open http://127.0.0.1:8000. To start again from nothing, stop the server and
delete the `var` folder.

## Local AI (optional)

The model chooses the case agent's next step and which link to open on a site.
It can only pick from a list the code gives it, and it never sets the risk score.
The agent loop is tested with scripted stand-ins; it has not yet been run with a
real model.

```powershell
ollama pull qwen3.5:4b
```

With Ollama running, the top bar names the model and "Why?" entries show `AI`.
Without it, fixed rules are used and the screen says so. Set `VALAI_MODEL` to
use another model.

To try the agent with the model: upload the sample file, press **Investigate
with agent** beside `TN-2026-1001`, then **Start**. Steps marked `AI` were chosen
by the model; steps marked `Rule` mean it gave no usable answer.

## Demo walk-through

1. Upload `demo/data/today_complaints.csv`.
2. Press **Investigate websites**.
3. Open `careerhub-jobs.test`: score, "Why?" steps and screenshots.
4. Press **Verify evidence**.
5. Save an officer decision, then download the draft notice.
6. Open **Linked cases**: three websites share a UPI ID and phone; the
   look-alike is not linked.
7. Change the dummy site's UPI ID with the command below, then press
   **Check again**.
8. Export to Excel, and try **Domain check**.

```powershell
Invoke-WebRequest -UseBasicParsing -Method Post -Uri http://127.0.0.1:8765/_admin/upi/careerhub-jobs.test -Body new.collect@ybl
```

## Tests

```powershell
.venv\Scripts\python -m pytest -q
```

## Safety limits

- The browser opens only the local `.test` dummy sites. It never types, submits
  a form or downloads.
- The server listens on this machine only and has no logins, so do not expose it
  on a network or load real complaint data.
- Domain check sends only the domain name to public services.

## Layout

```
backend/valai   analysis, evidence, review and API
backend/tests   automated tests
demo            sample data and dummy websites
frontend        React screens
```
