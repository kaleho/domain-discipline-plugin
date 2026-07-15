# Changelog

All notable changes to this project are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/); this project uses semantic versioning.

## [0.1.0] — 2026-07-15

Initial release.

### Added
- **Claude Code plugin** `domain-discipline`, distributed via the `kaleho` marketplace.
- **`domain` skill** — reference for the domain-knowledge CLI.
- **`domain-onboard` skill** — opt a repository into the discipline (creates `.domain/`, injects the
  discipline block into `CLAUDE.md` and `AGENTS.md`).
- **Six `/domain:` commands** — `discover`, `enhance`, `query`, `prune`, `export`, `import`.
- **`SessionStart` reminder hook** — emits the pre-build duplication check in repos that have a
  `.domain/` directory; silent otherwise, or with a `.domain-skip` opt-out.
- **`domain-tools` CLI** — pure-stdlib console script (packaged via `pyproject.toml`).
- **Codex support** — `install-codex.sh` symlinks the same skills into `~/.codex/skills/`; the
  discipline rides in `AGENTS.md`.
- Test suites: 76 pytest tests, plus bash tests for the hook and the Codex installer.

### Notes
- Domain data lives at `<project_root>/.domain/` (`business_logic.json`, `patterns_practices.json`,
  `guidance_guardrails.json`, plus `exports/` and `reports/`).
- Deferred to a future release: an MCP-server packaging of `domain-tools` for the most seamless
  shared Claude + Codex integration.
