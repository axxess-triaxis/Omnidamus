# AGENTS.md

Guidance for AI coding agents (Claude Code, Codex, Copilot, Cursor and others) working in this repository.

## Purpose

Omnidamus is the omnichannel conversational relay agent in the Triaxis stack (SMS, WhatsApp and email outreach and customer service), deployed with AWS SAM. Completed conversations are published to STILL.

## Repository map

- `src/omnidamus/`: agent, router, channels, inbound handling, AXXESS context, service layer
- `lambda_handler.py`, `template.yaml`: AWS Lambda entry point and SAM template
- `infra/reply-dns.yaml`: reply-domain DNS
- `azure/`: Azure Container Apps build of the routing agent (Bicep, image, deploy and smoke scripts); see `docs/AZURE.md`. Not deployed yet
- `scripts/`: `connect_inbound.py`, `start_conversation.py` operational helpers
- `tests/`: pytest suites with `fixtures/` and `conftest.py`
- `docs/`: `ARCHITECTURE.md`, `LIVE_VERIFICATION.md`, `SUBMISSION.md`

## Commands

```bash
pip install -r requirements-dev.txt   # needs Python 3.12 (pyproject, the lock and the Lambda image)
PYTHONPATH=src python -m pytest -q
cfn-lint template.yaml
```

## CI

`ci.yml` calls the shared `axxess-workflows` Python CI (pytest with `PYTHONPATH=src`, plus `cfn-lint template.yaml`) and RepoWatch on pull requests; `codeql.yml` runs CodeQL.

## Rules

- Runtime dependencies go in `[project] dependencies` in `pyproject.toml` (the Lambda image installs only those); dev-only packages go in the `dev` extra; `requirements-dev.in` holds only test-only additions such as `cfn-lint`.
- `requirements-dev.txt` is hash-pinned and compiled from `pyproject.toml` and `requirements-dev.in` (command in the `.in` file's header); recompile after changing either.
- `requirements.txt` is the runtime lock the Lambda image installs (`Dockerfile`, `--require-hashes`, wheels only); recompile it with the command in its header whenever `pyproject.toml` changes. `tests/test_locks.py` checks that its pins match `requirements-dev.txt`.
- Never send real messages from tests; channels are faked.
- Events published to STILL must follow STILL's versioned envelope; coordinate contract changes with the STILL repo.
- Ask before deploying (`sam deploy`) or changing `template.yaml` or `infra/`.
- Never commit secrets, tokens or `.env` files; document new variables by name only.
- Keep changes small and focused; match the style of the surrounding code.

## Further reading

- `docs/ARCHITECTURE.md`
- `docs/LIVE_VERIFICATION.md`: how live behaviour was verified
