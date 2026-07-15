# domain-discipline

Capture and enforce a project's **domain knowledge** so agents build on what your project already knows.

`domain-discipline` is a [Claude Code](https://code.claude.com) plugin plus a portable, pure-stdlib
CLI (`domain-tools`). It records domain knowledge as three rule families under `.domain/` that agents
can query and apply:

- **BL — Business Logic:** solution-specific rules (entities, state transitions, calculations).
- **PP — Patterns & Practices:** reusable technology patterns (frameworks, infra, UX conventions).
- **GG — Guidance & Guardrails:** validations, invariants, immutability and access constraints.

## Why

A durable, queryable knowledge base lets an agent respect your established rules and conventions
instead of re-deriving them each session. It also includes an optional pre-build check that can flag
when similar functionality may already exist — a useful safeguard, but secondary to the core value:
a lasting record of what your project knows.

## Install

### Claude Code

```
/plugin marketplace add kaleho/domain-discipline-plugin
/plugin install domain-discipline@kaleho
```

### The CLI (required by the skills/commands)

`domain-tools` is pure-stdlib (no dependencies):

```
uv tool install domain-discipline      # or: pip install domain-discipline
domain-tools --help
```

### Codex

Codex reads the open [Agent Skills](https://agentskills.io) standard. Symlink the same skills into
Codex's skills dir and make sure `domain-tools` is on PATH:

```
git clone https://github.com/kaleho/domain-discipline-plugin
bash domain-discipline-plugin/plugins/domain-discipline/scripts/install-codex.sh
```

On Codex the discipline rides in a repo's `AGENTS.md` (Codex has no session hook); `domain-onboard`
writes it there.

## Quick start

Opt a repository in:

```
/domain-onboard          # Claude Code: creates .domain/ + injects the discipline block
```

Populate from the existing codebase, then query it:

```
/domain:discover                         # extract BL/PP/GG rules from the code
/domain:query what rules exist for orders?
domain-tools query --project-root . --keywords "cache" --format markdown
```

## Commands

All commands are namespaced under `/domain:` and drive the `domain-tools` CLI:

| Command | Purpose |
|---|---|
| `/domain:discover` | Scan the codebase and generate the `.domain/` knowledge base |
| `/domain:enhance`  | Add rules from natural-language text |
| `/domain:query`    | Search rules with natural language |
| `/domain:prune`    | Remove rules by id or description (with impact analysis) |
| `/domain:export`   | Export portable PP rules + their GG cross-references |
| `/domain:import`   | Import PP rules from an export file (dedup/conflict aware) |

## Opt-in / opt-out

Activation is **by directory presence**: a repo is under discipline when `.domain/` exists (which
`/domain-onboard` creates). No `.domain/` → the plugin stays silent. Suppress even when `.domain/`
exists with a `.domain-skip` file at the repo root, or by listing the repo path in
`~/.claude/domain-skip-paths` (`$DOMAIN_SKIP_PATHS`).

## Data layout

```
.domain/
├── business_logic.json
├── patterns_practices.json
├── guidance_guardrails.json
├── exports/
└── reports/
```

## Development

```
uv run --with pytest --no-project pytest tests/     # 79 Python tests
bash tests/test_domain_detect.sh      # SessionStart hook (PASS=6)
bash tests/test_install_codex.sh      # Codex installer (PASS=5)
uv tool install .                     # build + install the CLI locally
```

Contributions follow **test-first development**: write the failing test, watch it go red, then make it
green. See `AGENTS.md` for the full agent/contributor guide.

## License

[0BSD](LICENSE) (BSD Zero-Clause) © 2026 Kaleho — use, modify, and redistribute freely, including in
proprietary/closed-source products, with **no attribution required**.
