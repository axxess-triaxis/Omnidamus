# CLAUDE.md

@AGENTS.md

## Claude Code

- Before you commit, run `PYTHONPATH=src python -m pytest -q && cfn-lint template.yaml` and fix every failure.
- Read the relevant files before editing; do not guess at APIs or file layouts.
- Ask before you push to `master` (the default branch), deploy anything, delete data, or change secrets, CI or infrastructure.
- Report what you verified and what you did not; never claim a check passed without running it.

## MCP servers and skills

Umbrella rule for all Triaxis repositories: whenever a task needs an MCP server, connector or skill, use the
MCPmarket connector or the Claude plugin marketplace first, and build one by hand only when neither has a fit.
Full rule: [AXXESSTRIAXIS `CLAUDE.md`, "MCP and Skills from the Marketplaces"](https://github.com/axxess-triaxis/AXXESSTRIAXIS/blob/main/CLAUDE.md#mcp-and-skills-from-the-marketplaces----standing-rule).
