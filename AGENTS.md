<!-- This file is the cross-tool agent guide. CLAUDE.md is kept byte-identical. -->
# domain-discipline — Agent Guide

This repo packages the **domain discipline** as a Claude Code plugin plus a portable, pure-stdlib
CLI (`domain-tools`). It captures a project's domain knowledge as **Business Logic (BL)**,
**Patterns & Practices (PP)**, and **Guidance & Guardrails (GG)** rules under `.domain/`, and guards
against building features that already exist.

## Layout

```
.claude-plugin/marketplace.json          marketplace "kaleho"
plugins/domain-discipline/
  .claude-plugin/plugin.json             plugin manifest
  skills/domain/                         tool-reference skill
  skills/domain-onboard/                 opt a repo into the discipline
  commands/domain/*.md                   /domain:discover|enhance|query|prune|export|import
  hooks/hooks.json                       SessionStart reminder (Claude)
  scripts/domain_tools.py                the CLI (stdlib only)
  scripts/domain-detect.sh               the SessionStart reminder script
  scripts/install-codex.sh               symlink skills into ~/.codex/skills (Codex)
tests/                                    pytest + bash suites
```

## Development

- **Run the tests** (all must stay green):
  ```
  uv run --with pytest --no-project pytest tests/        # 79 Python tests
  bash tests/test_domain_detect.sh         # SessionStart hook (PASS=6)
  bash tests/test_install_codex.sh         # Codex installer (PASS=5)
  ```
- **Install the CLI locally:** `uv tool install .` → `domain-tools --help`.
- **TDD is mandatory.** For any new or changed behavior, write the test first, watch it fail (red),
  then implement (green). Pure refactors keep the existing suite green throughout.

## Cross-tool use

- **Claude Code:** `/plugin marketplace add kaleho/domain-discipline-plugin` →
  `/plugin install domain-discipline@kaleho`.
- **Codex:** `bash plugins/domain-discipline/scripts/install-codex.sh` (symlinks the same skills into
  `~/.codex/skills/`), and ensure `domain-tools` is on PATH. The discipline rides in a repo's
  `AGENTS.md` (Codex has no session hook).

## This project dogfoods its own discipline

Run the **domain-onboard** skill to create `.domain/` here and inject the block below. The canonical,
always-current copy of the discipline text lives in `plugins/domain-discipline/skills/domain-onboard/SKILL.md`.

<!-- domain-discipline:start -->
## Domain Knowledge Discipline

When a `.domain/` directory is present, this repository is under **domain discipline**. Before
planning ANY new capability, feature, endpoint, or entity:

1. **Query the knowledge base:** `domain-tools query --project-root <root> --keywords "<terms>"`
2. **Search the codebase** for an existing implementation — the domain files record *rules*, not a
   feature inventory, so the code search is what catches a duplicate.

On any overlap, STOP and raise it with the user — naming what already exists and where — rather than
planning a possible duplicate. Rule-consistency is not license to build a duplicate. Opt out by
removing `.domain/` or adding a `.domain-skip` file at the repo root.
<!-- domain-discipline:end -->
