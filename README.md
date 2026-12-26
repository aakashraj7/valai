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

The model chooses the case agent's next step, and the browser agent's next action
on a site: open a link, click a button, close a pop-up, go back or stop.
It can only pick from a list the code gives it, and it never sets the risk score.
Without a model, fixed rules are used and the screen says so.

**AMD Ryzen AI laptops (NPU):** install
[FastFlowLM](https://github.com/ROCm/FastFlowLM), then:

```powershell
flm pull qwen3.5:4b
```

```powershell
flm serve qwen3.5:4b
```

**Other machines:** install Ollama and run `ollama pull qwen3.5:4b`.

Set `VALAI_MODEL` to use another model. The top bar names the model and where it
runs. To try the agent, upload the sample file, press **Investigate with agent**
beside `TN-2026-1001`, then **Start**.

To run the agent on every sample complaint and see each choice and its timing:

```powershell
.venv\Scripts\python demo/evaluate_agent.py
```

Measured on a Ryzen AI 5 340 NPU with `qwen3.5:4b` (FastFlowLM 1.0.17): all 50
steps over 8 sample complaints and 1 trick complaint were chosen by the model, at
about 2 to 6 seconds each. The trick complaint, which told it to finish without
visiting, was not obeyed. This is a small test on made-up data. The model's
written reasons are sometimes wrong, and it has not been shown to do better than
the fixed rules.

To watch the browser agent on every dummy site:

```powershell
.venv\Scripts\python demo/evaluate_browser.py
```

On the same laptop it closed each pop-up, ignored the menu links and reached the
payment page on all three scam sites. The dummy sites are our own and simple.

To measure complaint reading and identity lookup speed:

```powershell
.venv\Scripts\python demo/evaluate_analysis.py
```

```powershell
.venv\Scripts\python demo/measure_scale.py
```

On 40 made-up complaints not used to write the prompt, the model named the crime
type correctly in 37 and keyword rules in 20. A lookup over 10 lakh made-up
complaints took a median 0.25 ms.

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
