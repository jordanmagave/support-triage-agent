# Support Triage Agent

[![CI](https://github.com/jordanmagave/support-triage-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/jordanmagave/support-triage-agent/actions/workflows/ci.yml)
[![Checked with mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue)](https://www.python.org/)

An AI agent that turns a free-text support request into a governed ticket: it
classifies the request against a fixed catalog, suggests an action plan grounded
in the organization's own documents and past decisions, and opens the ticket in
the CRM with the right SLA and escalation level. A person always decides.

**This repository is a public extract of a private production system** that runs
the support desk of a K-12 school. The agent core is here, typed and tested; the
client-specific adapters are not. See [What was left out](#what-was-left-out).

```bash
uv sync
uv run python -m support_triage.demo   # one request through the whole graph, no credentials
./scripts/check.sh                      # ruff -> ruff format -> mypy --strict -> pytest
```

---

## The problem

Requests reached the school through WhatsApp, e-mail, phone calls and the front
desk. Each consultant triaged by memory: the same billing error could be handled
in two hours or two weeks depending on who picked it up, safeguarding reports sat
in the same queue as uniform questions, and nobody could say how long anything
took, because nothing was recorded the same way twice.

The school already had the answer on paper: a governance matrix listing every
request type with its category, escalation level, SLA and who is Responsible,
Accountable, Consulted and Informed. What was missing was a way to apply it to
every single request, at intake, without adding work to the front desk.

## How it works

```mermaid
flowchart LR
    A[Request<br/>any channel] --> B[classifier]
    B -->|type ID| C[(Governance<br/>catalog)]
    C -->|category, level,<br/>SLA, RACI| B
    B --> D[action_plan]
    D <-->|retrieve| E[(Documents +<br/>past deliberations)]
    D --> F[sync_crm]
    F --> G[CRM ticket<br/>+ plan comment<br/>+ AI snapshot]
    G --> H{{Consultant<br/>decides}}
```

1. **classifier** forces the model into structured output: one catalog ID, a
   short case-specific subject and a ten-word intent summary. The category,
   level, SLA and RACI are then **looked up**, never generated.
2. **action_plan** retrieves from two corpora, the institutional documents and
   the history of past deliberations, and asks the model for a numbered plan.
3. **sync_crm** opens the ticket with protocol `TKT-YYYYMMDD-NNNN`, attaches the
   plan as a comment and writes a snapshot of what the AI proposed.

## Design decisions

**The model picks from a list; it does not make things up.** The only thing the
classifier decides is an ID. Everything with consequences (who owns the case,
how many hours they have) comes from the catalog. An ID outside the catalog is
treated as a failure, not as a creative answer.

**Every failure ends in a ticket for a person.** Provider outage, timeout,
empty message, unknown ID, vector store down: each node contains its own
failure and degrades to *general triage, hand off to a human*. No node raises
into the graph. `test_a_provider_outage_still_ends_in_a_ticket_for_a_person`
covers the worst case end to end.

**Critical cases are routed by data, not by prompt.** Safeguarding and privacy
request types carry `forces_handoff` in the catalog. A prompt can be
jailbroken or drift; a flag in a frozen table cannot.

**Escalating does not skip the plan.** There is no conditional edge around
`action_plan`. A bullying report still gets a suggested plan and a ticket;
`handoff_to_human` changes who picks it up, not whether it exists.

**The AI's proposal is recorded so it can be audited.** The snapshot comment
lets the Deliberation stage compare what the AI suggested with what the
consultant finally chose. That *proposal changed* rate is the honest metric for
an assistant that only suggests: if people override the classification half
the time, the prompt or the catalog needs work, and now there is data to say so.

**The system learns from the team without fine-tuning.** Closed cases go into
the deliberations corpus, so the next similar request retrieves how the school
actually solved the last one.

**Ports and adapters, so the whole agent runs without a network.** The LLM, the
CRM, the vector index and the daily counter are `Protocol`s with in-memory
fakes. In production the same graph runs against Claude and Gemini on Vertex
AI, ChromaDB, Redis and a Bitrix24 pipeline.

## Architecture

```
src/support_triage/
├── domain/       # pure rules: catalog, pipeline state machine, NPS outcome,
│                 # ticket naming, markdown flattening, AI snapshot and diff
├── ports/        # Protocols: LLM, CRM, VectorStore, DailyCounter
├── agents/       # LangGraph state, the three nodes and the graph
├── fakes/        # in-memory adapters for every port
└── demo.py       # one request end to end
```

The pipeline itself is a small state machine
(`Registered -> Analysis -> N1/N2/N3 -> Deliberation -> Response -> Feedback -> Won/Lost`),
where escalation only goes up and an NPS above 6 closes the case as won.

## Stack

Python 3.13, LangGraph, Pydantic v2, pytest with pytest-asyncio, mypy in strict
mode, Ruff, uv, GitHub Actions. In production also FastAPI, Claude and Gemini
(Vertex AI), ChromaDB, Redis, BigQuery for telemetry, and Bitrix24 as the CRM.

## Tests

```
ruff check .
ruff format --check .
mypy --strict
pytest -q
```

CI runs the same steps plus the demo on every push. The suite covers the
catalog invariants, every legal and illegal stage transition, each node's happy
path and each of its failure modes, and the graph end to end.

## What was left out

The production repository also has the FastAPI routes (web form intake with
one-time tokens, inter-service API, CRM webhooks for each stage), the Bitrix24,
Redis, GCS, ChromaDB and BigQuery adapters, the WhatsApp response and NPS flow,
document ingestion, and the deployment.

Those parts encode a client's CRM field IDs, pipeline layout, document corpus
and infrastructure, and publishing them would expose a third party to show my
own work. The catalog here is a synthetic, reduced version of the real one: the
structure and the rules are the production ones, the list is illustrative.
