#!/bin/bash
# Shift-left checks. Runs before every push (.githooks/pre-push) and in CI. Never push with a failing check.
set -euo pipefail
cd "$(dirname "$0")/.."
step() { printf '\n== %s\n' "$*"; }

step "secrets (gitleaks)"
docker run --rm -v "$PWD":/repo:ro zricethezav/gitleaks:v8.30.1 git /repo --no-banner --redact

step "static analysis (semgrep)"
docker run --rm -v "$PWD":/src:ro semgrep/semgrep:1.180.0 semgrep scan --config p/default --config p/python \
  --config p/dockerfile --config p/secrets --error --quiet --metrics=off /src

step "dependencies and config (trivy fs)"
docker run --rm -v "$PWD":/src:ro -v trivy-cache:/root/.cache aquasec/trivy:0.75.0 fs --quiet \
  --scanners vuln,misconfig,secret --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 /src

step "tests"
docker run --rm -v "$PWD/apps/api":/src:ro -w /tmp/w -e PYTHONPATH=src python:3.12-slim sh -c \
  "cp -r /src/. . && pip install -q -r requirements.txt -r requirements-dev.txt && python -m pytest -q"

printf '\nAll checks passed.\n'
