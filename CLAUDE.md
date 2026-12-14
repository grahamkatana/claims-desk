# claims-desk: working rules

Claims assistant for insurance assessors on Azure (AI-103 study project). Rules for anyone, human or agent:

1. **Tasks first.** Split work into numbered tasks in `tasks/<topic>_DD_MM_YYYY.md`. One commit per task:
   `Task N: <name>`, ticked off in the same commit.
2. **No AI attribution in commits.** Never add `Co-Authored-By` or "Generated with" lines to commits or PRs.
3. **TDD.** Write the failing test first. Tests live in `tests/`, mirroring `app/`, and mock Azure at the edge
   (`app/core/azure.py` is the only file that calls Azure). Run them with `uv run pytest`.
4. **Vertical slices.** One folder per feature under `app/features/`; logic in `service.py`, routes thin.
   Dependencies with uv only: `uv add <pkg>` (or `uv add --dev`), commit `uv.lock`; no requirements.txt.
   `exclude-newer = "7 days"` in pyproject (semgrep enforces it): never install a release younger than a week.
5. **The model never does maths or dates.** Excess, limits and waiting periods come from `app/features/rules`. Every answer
   cites a page or is withheld; no relevant hit means no model call.
6. **Security.** `scripts/check.sh` (gitleaks, semgrep, trivy, tests) runs before every push
   (`git config core.hooksPath .githooks`) and in CI. Containers: non-root, read-only, `cap_drop: [ALL]`,
   `no-new-privileges`. Secrets only in `.env` (git-ignored) or Coolify env vars. No real claimant data, ever.
7. **Budget.** Azure spend at most R300 a month: AI Search Free tier, Document Intelligence S0 (F0 reads only 2 pages
   per request), F0 for the other AI services, budget alerts, nothing always-on
   while learning.
8. **Notes.** After each task write `notes/<topic>_DD_MM_YYYY.md` (what changed, why, how verified).
