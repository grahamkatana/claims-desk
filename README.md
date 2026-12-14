# Claims Desk

An assistant for insurance claims assessors, built on Azure AI. A claim arrives with a description, a repair quote
and photos. Claims Desk finds the policy clauses that apply and cites their pages, works out excess and limits in
code, and drafts a recommendation that a human assessor approves.

Three rules shape everything:

1. **Every answer cites a page, or it is withheld.** No relevant clause means "not found", without calling a model.
2. **The model never does maths or dates.** Excess, cover limits and waiting periods are plain, tested Python.
3. **A person decides.** The system drafts; an assessor approves, declines or asks for more.

For the shape of the system in diagrams, read [Architecture.md](Architecture.md) first.

## Status

Built in weekly slices; each task is committed separately (see [`tasks/`](tasks/)).

| Week | Slice | Status |
|---|---|---|
| 1 | Policy ingestion, hybrid search, cited Q&A with grounding guard, rules engine, API, CI/CD | Built (Azure wiring untested until resources exist) |
| 2 | Claim intake: invoice extraction, PII redaction, Content Safety | Planned |
| 3 | Agent with `search_policy`, `calc_excess`, `check_waiting_period` tools | Planned |
| 4 | Assessor UI, approval flow, Teams notification via Microsoft Graph | Planned |
| 5 | Evaluation set, tracing, cost per claim | Planned |
| 6 | AI-103 exam and a recorded demo | Planned |

## Architecture

```mermaid
flowchart LR
    subgraph Clients
        direction TB
        CLI["CLI<br/>python -m app"]
        UI["Assessor UI"]:::planned
    end

    subgraph API["Claims Desk API: FastAPI in Docker"]
        direction TB
        ING["ingestion<br/>page chunker"]
        ASK["ask<br/>cited answers + guard"]
        RET["retrieval<br/>hybrid search"]
        RULES["rules<br/>excess, limits, dates"]
        AGENT["agent"]:::planned
        ADAPT["core/azure.py<br/>the only Azure caller"]
    end

    subgraph AZ["Azure AI"]
        direction TB
        SEARCH[("AI Search")]
        DOCINT["Document Intelligence"]
        AOAI["Azure OpenAI"]
        SAFETY["Content Safety + PII"]:::planned
        GRAPH["Graph: Teams"]:::planned
    end

    CLI --> ING
    CLI --> ASK
    UI -- "Bearer token" --> ASK
    ASK --> RET
    AGENT --> RET
    AGENT --> RULES
    ING --> ADAPT
    RET --> ADAPT
    ASK --> ADAPT
    AGENT --> ADAPT
    ADAPT --> SEARCH
    ADAPT --> DOCINT
    ADAPT --> AOAI
    ADAPT --> SAFETY
    ADAPT --> GRAPH

    classDef planned stroke-dasharray: 5 5,fill:#f6f6f6,color:#666
```

Dashed boxes are planned. Ingestion, the ask flow, the claim decision flow, security boundaries and the deploy
pipeline each have their own diagram in [Architecture.md](Architecture.md).

## Tech stack

| Layer | Choice |
|---|---|
| API | Python 3.14, FastAPI, Uvicorn |
| Search | Azure AI Search: hybrid keyword + vector query, HNSW index |
| Documents | Azure AI Document Intelligence (`prebuilt-layout`) |
| Models | Azure OpenAI: one chat deployment, one embedding deployment |
| Money and dates | Python `Decimal` and `date`, rounded half up to the cent |
| Packaging | uv, `pyproject.toml` + `uv.lock` |
| Tests | pytest, Azure mocked at the edge |
| Security gate | gitleaks, semgrep, trivy, tests (`scripts/check.sh`) |
| Deploy | Docker (hardened), Coolify, GitHub Actions |

## Folder structure

```text
app/
  main.py                    FastAPI app: create_app() for tests, build() for production
  __main__.py                CLI: create-index, ingest, ask
  core/
    config.py                every setting (CD_* environment variables)
    azure.py                 the only code that calls Azure
  features/
    ask/service.py           cited answers and the grounding guard
    retrieval/service.py     hybrid query and the index schema
    ingestion/chunker.py     page-exact chunking
    rules/service.py         excess, limits, waiting periods
tests/                       mirrors app/: one test file per feature
scripts/check.sh             security gate, run before every push and in CI
docker-compose.yml           local run, published on 127.0.0.1:8810 only
requests.http                every endpoint, including the requests that must fail
docker-compose.coolify.yml   production on Coolify, secrets from Coolify
tasks/  notes/               task list per slice, and a note per change
```

## Setup

Needs [uv](https://docs.astral.sh/uv/) and, for the security gate, Docker.

```bash
git clone git@github.com:grahamkatana/claims-desk.git && cd claims-desk
uv sync                                   # Python 3.14 and dependencies from uv.lock
uv run pytest                             # 28 tests, no Azure account needed
git config core.hooksPath .githooks       # run scripts/check.sh before every push
cp .env.example .env                      # then fill in your Azure endpoints and keys
```

## Configuration

All settings are environment variables with the `CD_` prefix, read by `app/core/config.py`. Locally they come
from `.env` (git-ignored); on Coolify they are set as secret environment variables.

| Variable | What it is |
|---|---|
| `CD_API_TOKEN` | Bearer token for the API, at least 32 characters |
| `CD_SEARCH_ENDPOINT`, `CD_SEARCH_KEY` | Azure AI Search service URL and admin key |
| `CD_SEARCH_INDEX` | Index name (default `policies`) |
| `CD_DOCINTEL_ENDPOINT`, `CD_DOCINTEL_KEY` | Document Intelligence resource |
| `CD_OPENAI_ENDPOINT`, `CD_OPENAI_KEY` | Azure OpenAI resource |
| `CD_CHAT_DEPLOYMENT`, `CD_EMBED_DEPLOYMENT` | Your deployment names for the chat and embedding models |
| `CD_EMBED_DIMS` | Embedding size (default 1536) |
| `CD_MIN_SCORE` | Relevance floor below which a hit is ignored (default 0; tuned against the golden set) |

Make the API token with `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`.

## Running

```bash
uv run python -m app create-index                         # create or update the search index
uv run python -m app ingest ~/policies/*.pdf              # read, chunk, embed and upload policy wordings
uv run python -m app ask "Is hail damage to my car covered?"
uv run uvicorn app.main:build --factory --port 8810       # the API on http://127.0.0.1:8810
docker compose up -d --build                              # or the hardened container, on 127.0.0.1:8810
```

## HTTP API

Interactive docs are switched off in every environment; this section is the reference. For clickable requests,
open [`requests.http`](requests.http) with the VS Code REST Client extension: it reads your token from `.env`, so
no secret is ever typed into the file. Local runs use port 8810; inside the container the API listens on 8000.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/healthz` | none | Liveness: `{"status": "ok"}` |
| POST | `/api/v1/ask` | Bearer token | A cited answer about the policy wording |

```bash
curl -s -X POST http://127.0.0.1:8810/api/v1/ask \
  -H "Authorization: Bearer $CD_API_TOKEN" -H "Content-Type: application/json" \
  -d '{"question": "What is the excess for windscreen claims?"}'
```

```json
{
  "text": "Windscreen claims carry a fixed excess of R1,000 [1].",
  "citations": [{"n": 1, "doc_id": "motor-policy.pdf", "page": 14}],
  "withheld": false
}
```

The example is illustrative. When nothing relevant is found, `text` is "I couldn't find this in the policy
wording." with no citations. When the model's answer has no citation, or cites a source that was never sent, the
same text comes back with `"withheld": true`. Questions are limited to 2,000 characters; a missing or wrong token
returns 401.

## Testing

Tests are written before the code they cover and live in `tests/`, mirroring `app/`. Azure is never called: the
retrieval tests use a fake search client, and the ask tests use a fake model, so the whole suite runs offline in
a few seconds.

```bash
uv run pytest
```

Worth reading as specifications: `tests/features/rules/test_service.py` (money and dates) and
`tests/features/ask/test_service.py` (when an answer is withheld).

## Security

- **Shift-left gate:** `scripts/check.sh` runs gitleaks (secrets), semgrep (static analysis), trivy (vulnerable
  dependencies and Dockerfile issues) and the tests. It runs before every push through `.githooks/pre-push`, and
  again in CI.
- **Supply chain:** `exclude-newer = "7 days"` makes uv ignore any release younger than a week; `uv.lock` pins every
  version and the Docker build installs with `--frozen`; GitHub Actions are pinned by commit SHA.
- **Container:** non-root user, read-only filesystem, all Linux capabilities dropped, `no-new-privileges`, memory
  and process limits.
- **API:** constant-time token comparison, input length limits, docs and OpenAPI schema off.
- **Secrets:** only in `.env` (git-ignored) or Coolify environment variables. CI runs with read-only repo access.
- **Data:** public policy wordings and made-up claims only. PDFs and `data/` are git-ignored.

## Deployment

A push to `main` runs the same `check.sh` in GitHub Actions. Only when it passes does CI call Coolify's deploy
webhook with a deploy-only token; Coolify then builds `docker-compose.coolify.yml` behind its HTTPS proxy. Coolify's
own auto-deploy stays off, so nothing reaches the server without passing the checks. Until the secrets
`COOLIFY_TOKEN` and `COOLIFY_DEPLOY_URL` exist, the deploy step skips cleanly.

## Cost

The project runs within a budget of R300 a month: AI Search on the Free tier, Document Intelligence on S0 (pay
per page, only when ingesting; the free F0 tier analyses only the first 2 pages of each request), the free tiers of
the language and safety services, small models, and a budget alert at R150 and R300. Nothing runs
around the clock while it is in development.

## Test data

Policy wordings used for testing are publicly published documents; claims are invented. The app carries no
insurer's name or branding, and no real claimant data is ever stored or committed.
