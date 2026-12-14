# Claims Desk

An assistant for insurance claims assessors, built on Azure. A claim comes in with a description, a quote and photos;
the agent finds the policy clauses that apply and cites their pages, works out excess and limits in code, and drafts a
recommendation that a human assessor approves.

**Status:** week 1 of 6. Cited Q&A over policy wordings with a grounding guard.

## How it works (week 1)
- `slices/ingestion`: Document Intelligence reads each PDF page; chunks never cross a page, so citations are exact.
- `slices/retrieval`: one hybrid query (keyword + vector) on Azure AI Search.
- `slices/ask`: numbered sources go to the model; an answer with no citation, or a citation to a source that does not
  exist, is withheld. No relevant hit means "not found" without a model call.
- `slices/rules`: excess (fixed, or a percentage with a minimum), cover limits and waiting periods, in `Decimal`.

## Run
```bash
python3 -m venv .venv && .venv/bin/pip install -r apps/api/requirements.txt -r apps/api/requirements-dev.txt
cd apps/api && PYTHONPATH=src ../../.venv/bin/python -m pytest -q     # tests, no Azure needed
cp ../../.env.example ../../.env                                       # then fill in your Azure keys
PYTHONPATH=src ../../.venv/bin/python -m claims create-index
PYTHONPATH=src ../../.venv/bin/python -m claims ingest ~/policies/*.pdf
PYTHONPATH=src ../../.venv/bin/python -m claims ask "Is hail damage covered?"
```
Test data: public policy wordings and made-up claims only.
