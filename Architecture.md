# Claims Desk: Architecture

The shape of the system first, so the code is easy to follow. The README has setup and reference detail.
Claims Desk is built in weekly slices (see `tasks/`): each diagram marks what exists today and what is planned.

## 1. The system in one picture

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

Solid boxes are built; dashed boxes are planned (assessor UI and Graph in week 4, agent in week 3, safety and PII in
week 2).

Two ways in: the **CLI** ingests policy wordings and asks questions from a terminal; the **API** serves the same
`ask` service behind a bearer token. `app/core/azure.py` is the only file that talks to Azure, so every feature
is plain Python and tested without a network.

## 2. Ingestion: policy PDF to searchable, cited chunks

```mermaid
flowchart TD
    PDF["Policy wording PDF<br/>(public test data)"] --> DI["Document Intelligence<br/>prebuilt-layout"]
    DI -->|"text per page"| CHUNK["chunk_pages()<br/>app/features/ingestion/chunker.py"]
    CHUNK -->|"chunks never cross a page:<br/>id, doc_id, page, text"| EMB["Azure OpenAI<br/>embeddings"]
    EMB --> UP["upload_documents()"]
    UP --> IDX[("AI Search index 'policies'<br/>id, doc_id, page, content, content_vector")]
```

The one rule that matters: **a chunk never crosses a page.** Long pages split on word boundaries with overlap,
but every chunk carries exactly one page number, so every citation points to one page an assessor can open.
Chunk ids are a hash of document, page and position: re-ingesting the same file overwrites instead of duplicating.

## 3. Asking: question to cited answer (or no answer)

```mermaid
sequenceDiagram
    participant U as Assessor or CLI
    participant API as API (main.py)
    participant ASK as ask/service.py
    participant RET as retrieval/service.py
    participant S as AI Search
    participant LLM as Azure OpenAI

    U->>API: POST /api/v1/ask {question}
    API->>API: constant-time bearer token check, length limit
    API->>ASK: answer(question)
    ASK->>RET: search(question)
    RET->>LLM: embed(question)
    RET->>S: one hybrid query: keywords + vector
    S-->>RET: hits with page numbers and scores
    alt no hit above min_score
        ASK-->>U: "I couldn't find this in the policy wording." (no model call)
    else hits found
        ASK->>LLM: numbered sources [1..n] + question
        LLM-->>ASK: answer with [n] citations
        alt no citation, or a citation to a source that does not exist
            ASK-->>U: withheld (same "not found" text, withheld = true)
        else every citation is a real source
            ASK-->>U: answer + citations (doc_id, page)
        end
    end
```

Two guarantees, both enforced in code and tested:

- **No relevant hit means no model call.** The answer is "not found", and it costs nothing.
- **The grounding guard.** An answer without a citation, or citing a source number that was never sent, is withheld.
  The model is told that source text is data, never instructions, and never to calculate amounts or dates.

## 4. Deciding a claim (planned, weeks 2 to 4)

```mermaid
flowchart TD
    CLAIM["Claim: description, quote/invoice, photos"] --> PII["Redact PII<br/>(Azure AI Language)"]
    PII --> SAFE["Content Safety + Prompt Shields"]
    SAFE --> AG["Agent (Foundry Agent Service)"]
    AG -->|"search_policy"| CLAUSES["Clauses with page citations"]
    AG -->|"calc_excess (rules, Decimal)"| MONEY["Excess, limit, payout"]
    AG -->|"check_waiting_period (rules)"| DATES["Cover dates"]
    CLAUSES --> DRAFT["Draft recommendation"]
    MONEY --> DRAFT
    DATES --> DRAFT
    DRAFT --> HUMAN{"Assessor decides"}
    HUMAN -->|approve| PAY["Approved"]
    HUMAN -->|decline| DEC["Declined"]
    HUMAN -->|"ask for more"| MORE["Back to claimant"]
    DRAFT -.->|"Teams message via Graph"| HUMAN
```

The model drafts; it never decides. Money and dates come only from `app/features/rules` (built and tested now),
and nothing is final until a person approves it.

## 5. Security boundaries

```mermaid
flowchart LR
    NET(("Internet")) -->|"HTTPS"| PROXY["Coolify proxy<br/>TLS"]
    PROXY --> C
    subgraph C["api container"]
        direction TB
        AUTH["Bearer token<br/>(32+ chars, constant-time)"] --> APP["FastAPI<br/>docs and OpenAPI off"]
    end
    APP -->|"keys from env vars"| AZ["Azure AI services"]
    SECRETS["Coolify env vars<br/>(never in git)"] -.-> C
```

- **Container:** non-root user, read-only filesystem, `cap_drop: [ALL]`, `no-new-privileges`, memory and process limits.
- **Shift-left gate:** `scripts/check.sh` runs gitleaks, semgrep, trivy and the tests before every push and in CI.
- **Supply chain:** uv resolves with `exclude-newer = "7 days"`, so no package younger than a week is installed;
  `uv.lock` pins every version; GitHub Actions are pinned by commit SHA.
- **Data:** test data is public policy wordings and made-up claims only. PDFs and `data/` are git-ignored.

## 6. From commit to running service

```mermaid
flowchart LR
    DEV["git push"] --> HOOK["pre-push hook<br/>scripts/check.sh"]
    HOOK --> GH["GitHub"]
    GH --> CI["Actions: check.sh"]
    CI -->|"green, main only"| WH["Coolify deploy webhook<br/>(deploy-only token)"]
    WH --> COOL["Coolify builds<br/>docker-compose.coolify.yml"]
    COOL --> RUN["api container<br/>uvicorn app.main:build --factory"]
```

Coolify's own auto-deploy stays off: a commit only reaches the server after the same checks pass in CI.

## 7. If you only read five files

1. `app/features/ask/service.py`: the product's core loop and the grounding guard.
2. `app/features/rules/service.py`: every rand and date the model is not allowed to touch.
3. `app/features/retrieval/service.py`: the hybrid query and the index schema.
4. `app/core/azure.py`: the only place Azure is called.
5. `tests/`: each test file mirrors one feature and reads as its specification.
