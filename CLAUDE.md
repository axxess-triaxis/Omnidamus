# CLAUDE.md

@AGENTS.md

## Claude Code

- Before you commit, run `PYTHONPATH=src python -m pytest -q && cfn-lint template.yaml` and fix every failure.
- Read the relevant files before editing; do not guess at APIs or file layouts.
- Ask before you push to `master` (the default branch), deploy anything, delete data, or change secrets, CI or infrastructure.
- Report what you verified and what you did not; never claim a check passed without running it.
