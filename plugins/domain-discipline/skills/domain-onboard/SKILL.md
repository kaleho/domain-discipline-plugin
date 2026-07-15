---
name: domain-onboard
description: >-
  Bootstrap the domain discipline into the current repository — opt this project in. Trigger on
  "set up domain discipline", "onboard this repo to domain", "initialize domain here", "enable the
  domain knowledge base", or `/domain-onboard`. Creates the .domain/ knowledge base and injects the
  Domain Knowledge Discipline block into CLAUDE.md and AGENTS.md so the pre-build duplication check
  applies in both Claude Code and Codex. Idempotent; non-destructive.
---

# Domain Onboard — opt a repository into the domain discipline

Opting in is **by directory presence**: once `.domain/` exists, this repo is under domain
discipline. On Claude Code the bundled `SessionStart` hook then emits a reminder each session; on
Codex the discipline rides in `AGENTS.md`. This skill establishes both, once, safely.

Prerequisite: the `domain-tools` CLI on PATH (`uv tool install domain-discipline`, or `pip install
domain-discipline`). It is pure-stdlib.

## Steps

1. **Resolve the project root.** Use the git top-level (`git rev-parse --show-toplevel`) or, if not a
   git repo, the current working directory. Call it `<root>`. If `<root>/.domain/` already exists,
   report that the repo is already onboarded and skip to step 4 (idempotent).

2. **Create the `.domain/` knowledge base** with three empty, valid schema files:
   - `<root>/.domain/business_logic.json`:
     ```json
     { "last_updated": "", "entities": [], "technology_stack": [], "rules": [] }
     ```
   - `<root>/.domain/patterns_practices.json`:
     ```json
     { "last_updated": "", "technology_stack": [], "rules": [] }
     ```
   - `<root>/.domain/guidance_guardrails.json`:
     ```json
     { "last_updated": "", "field_validations": [], "business_invariants": [], "immutability_rules": [], "access_control_rules": [], "encapsulation_rules": [] }
     ```
   (The CLI also creates `.domain/` on first write, but seeding here makes the opt-in immediate.)

3. **Inject the discipline block** into BOTH `<root>/CLAUDE.md` and `<root>/AGENTS.md` (create either
   file if missing). Append the fenced block below **verbatim**. It is idempotent: if a
   `<!-- domain-discipline:start -->` marker is already present in a file, leave that file unchanged.
   Keep it lean — Codex caps combined AGENTS.md at 32 KiB.

   ```markdown
   <!-- domain-discipline:start -->
   ## Domain Knowledge Discipline

   This repository is under **domain discipline** (a `.domain/` directory is present). Domain
   knowledge is captured as Business Logic (BL), Patterns & Practices (PP), and Guidance & Guardrails
   (GG) rules under `.domain/`, maintained via the `domain-tools` CLI (`/domain:discover`,
   `/domain:enhance`, `/domain:query`, `/domain:prune`, `/domain:export`, `/domain:import`).

   ### Pre-Build Duplication Check (MANDATORY)

   Before planning ANY new capability, feature, endpoint, or entity, run a two-part existence check
   and surface the results BEFORE proposing a plan:

   1. **Query the knowledge base:** `domain-tools query --project-root <root> --keywords "<terms>" [--entity <Entity>]`
   2. **Search the codebase** (grep/glob) for an existing implementation — the domain files record
      *rules*, not a feature inventory, so the code search is what actually catches a duplicate.

   On any overlap (an existing rule constrains the same entity, OR code already implements comparable
   behavior), STOP and raise it with the user — naming what already exists and where — rather than
   planning a possible duplicate. Rule-consistency is NOT license to build: a feature can be fully
   rule-consistent and still be a duplicate.

   To opt out: remove `.domain/`, or add a `.domain-skip` file at the repo root.
   <!-- domain-discipline:end -->
   ```

4. **Offer to populate.** Ask the user whether to run `/domain:discover` now to extract BL/PP/GG rules
   from the existing codebase, or to start with the empty knowledge base and add rules incrementally
   via `/domain:enhance`.

5. **Confirm.** Report: `.domain/` created (or already present), discipline block injected into
   `CLAUDE.md` and `AGENTS.md`, and that the opt-in is active (Claude SessionStart reminder + Codex
   AGENTS.md). Note the opt-out escape hatches (`.domain-skip`, or removing `.domain/`).
