# Claims Desk

An assistant for insurance claims assessors, built on Azure. A claim comes in with a description, a quote and photos;
the agent finds the policy clauses that apply and cites their pages, works out excess and limits in code, and drafts a
recommendation that a human assessor approves.

**Status:** week 1 of 6. Cited Q&A over policy wordings with a grounding guard.

## How it works (week 1)
- `app/features/ingestion`: Document Intelligence reads each PDF page; chunks never cross a page, so citations are exact.
- `app/features/retrieval`: one hybrid query (keyword + vector) on Azure AI Search.
- `app/features/ask`: numbered sources go to the model; an answer with no citation, or a citation to a source that does not
  exist, is withheld. No relevant hit means "not found" without a model call.
- `app/features/rules`: excess (fixed, or a percentage with a minimum), cover limits and waiting periods, in `Decimal`.

## Run
Needs [uv](https://docs.astral.sh/uv/).
```bash
uv sync                                          # Python 3.14 + dependencies from uv.lock
uv run pytest                                    # tests, no Azure needed
cp .env.example .env                             # then fill in your Azure keys
uv run python -m app create-index
uv run python -m app ingest ~/policies/*.pdf
uv run python -m app ask "Is hail damage covered?"
uv run uvicorn app.main:build --factory          # API on :8000
```
Test data: public policy wordings and made-up claims only.
