# Inbox Copilot

**An AI agent that organizes an Outlook mailbox by project, stage and urgency, and tells you what to do first.**

Built for a common sales and marketing ops problem: an associate brand manager at a wine company gets mail from distributors, printers, compliance, finance, operations and leadership, all about different brands at different points in their lifecycle. Important items (a rejected TTB label approval, a stockout at a distributor) get buried under newsletters and FYIs.

Inbox Copilot reads each new email and:

1. Tags it with a **project** (which brand or initiative it is about)
2. Tags it with a **stage** (concept, packaging, compliance, pricing, production, launch, reporting)
3. Scores **urgency** (High, Medium, Low) from deadlines, urgent language and who sent it
4. Flags High items, files Low items into a Reference folder, and suggests a **next step**
5. Produces a **daily digest** that lists what to do first

> All data in this repo is synthetic. "Ridgeline Wine Co." and its brands are fictional.

## How it works

```mermaid
flowchart LR
    A[New email in Outlook] ==> B[Inbox Copilot]
    T[(taxonomy.yaml<br/>projects, stages, urgency rules)] ==> B
    B ==> C{Urgency}
    C ==>|High| D[Flag + Urgent category]
    C ==>|Medium| E[Follow Up category]
    C ==>|Low| F[Move to Reference]
    B ==> G[Daily digest]
```

There are two ways to run the same agent:

| Version | Best for | Where |
|:-|:-|:-|
| **Copilot Studio + Power Automate** | Business teams already on Microsoft 365. No code, owned by the team. | [`copilot-studio/`](copilot-studio/agent-instructions.md) |
| **Python + Microsoft Graph** | Testing, version control, and running without an AI licence. | [`src/inbox_copilot/`](src/inbox_copilot/) |

The Python version has two classification engines that return the same output:

- **Rules engine (default):** keyword scoring from `taxonomy.yaml`. Free, instant, works offline, and every decision comes with the reasons behind it.
- **LLM engine (optional):** sends the email and the taxonomy to Azure OpenAI and requires strict JSON back. If the model returns a label outside the taxonomy or fails, the email falls back to the rules engine so nothing gets stuck.

## Try it in 30 seconds (no Outlook account needed)

```bash
pip install -r requirements.txt
PYTHONPATH=src python -m inbox_copilot demo
```

This sorts the 12 sample emails in `data/sample_emails.json` and writes `output/classified.json` and `output/digest.md`. See [`docs/sample-digest.md`](docs/sample-digest.md) for the result.

Example of one classified email:

```json
{
  "subject": "COLA rejected: Laguna Rose 2025 back label",
  "project": "Laguna Rose",
  "stage": "Compliance (TTB/COLA)",
  "urgency": "High",
  "outlook_categories": ["Proj: Laguna Rose", "Stage: Compliance (TTB/COLA)", "Urgent"],
  "next_action": "Check the TTB/COLA status and send any corrections to compliance.",
  "reasons": [
    "project keywords: laguna, rose",
    "stage keywords: cola, ttb, rejected, correction",
    "urgent language: rejected",
    "deadline 2026-12-08 is within 2 days"
  ]
}
```

## Run it on a real mailbox

1. In Microsoft Entra ID, register an app with the delegated permission **Mail.ReadWrite** and turn on **Allow public client flows**.
2. Copy `.env.example` to `.env` and fill in `GRAPH_CLIENT_ID` and `GRAPH_TENANT_ID`, then load it into your shell.
3. Preview first. This reads your unread inbox and prints the digest without changing anything:

   ```bash
   PYTHONPATH=src python -m inbox_copilot live
   ```

4. When the preview looks right, apply the categories, flags and folder moves:

   ```bash
   PYTHONPATH=src python -m inbox_copilot live apply
   ```

The app uses delegated sign in, so it can only reach the mailbox of the person who signs in. It never sends, replies to or deletes email.

## Make it yours

Everything team specific lives in [`src/inbox_copilot/taxonomy.yaml`](src/inbox_copilot/taxonomy.yaml): brand names and nicknames, lifecycle stages, urgent words, VIP senders and domains, the deadline window, and which Outlook categories and folders to use. Swap the wine brands for your own accounts, products or deals and the agent works for any team.

## Project layout

```
copilot-studio/        No-code build: agent instructions, flow steps, JSON schema
data/                  Synthetic sample emails
docs/                  Sample digest output
src/inbox_copilot/
  taxonomy.yaml        Projects, stages, urgency rules, Outlook actions
  classifier.py        Rules engine, LLM engine, deadline parser
  graph_client.py      Microsoft Graph: read mail, set categories, flag, move
  digest.py            Daily Markdown digest
  __main__.py          demo / live / live apply
tests/                 pytest suite
```

## Tests

```bash
pytest
```

## Why I built this

At Unum I built a Microsoft Copilot agent for Broker of Record changes: drop in the broker email and attachments, and it fills the home office template and points out missing information. It cut processing time per request from about 25 minutes to 10. Inbox Copilot applies the same idea one step earlier, to the inbox itself, so the right emails reach the right workflow first.

## About the author

**Jake McGeough** builds sales and revenue operations systems: CRM rollouts, reporting and dashboards, and AI agents that take manual work off sales and account teams.

[LinkedIn](https://www.linkedin.com/in/jacob-mcgeough) · [More projects](https://github.com/jmcgeough)

© 2026 Jacob McGeough. All rights reserved.
