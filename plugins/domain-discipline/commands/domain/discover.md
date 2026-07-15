# Domain Discover: Automated Domain Knowledge Extraction

Scan the current project's codebase and produce structured domain knowledge files at `.domain/`. This extracts Business Logic (BL), Patterns & Practices (PP), and Guidance & Guardrails (GG) rules as defined in CLAUDE.md.

**Arguments**: `$ARGUMENTS` = `[mode] [scope]`
- **mode**: `fresh` (default) — regenerate all domain files; `incremental` — merge with existing `.domain/` files
- **scope**: optional directory path to limit discovery (e.g., `src/`, `backend/`)

Parse `$ARGUMENTS` to determine mode and scope. If the first argument is a path (contains `/` or matches a directory), treat it as scope with mode=fresh. If no arguments, use mode=fresh with no scope filter.

---

## Phase 0: Reconnaissance (Main Agent)

Perform all of these steps directly (no subagents).

### Step 1: Locate Project Root

Starting from the current working directory, find the project root by looking for markers: `.git`, `package.json`, `Cargo.toml`, `go.mod`, `pyproject.toml`, `pom.xml`, `build.gradle`, `Makefile`, `composer.json`, `Gemfile`, `*.sln`, `*.csproj`. Walk upward if needed. If none found, use the current working directory as root.

### Step 2: Read Existing State (if incremental mode)

```bash
domain-tools discover --project-root <project_root> --read-state
```

Store the response for later reference — it contains existing rules, entities, and max IDs.

### Step 3: Structural Scan

Build a **Project Profile** by gathering:

1. **Top-level directory listing** — run `ls -la` at the project root
2. **Language & framework detection** — read config files (`package.json`, `Cargo.toml`, `go.mod`, `pyproject.toml`, etc.)
3. **File count by extension** — count files by type (respecting scope if set)
4. **Entry points** — look for `main.*`, `index.*`, `app.*`, `server.*`, `cmd/`, `src/main.*`
5. **README** — read README.md or README if present (first 100 lines)
6. **Semantic directories** — identify which exist: `models/`, `domain/`, `entities/`, `services/`, `handlers/`, `controllers/`, `routes/`, `api/`, `types/`, `schemas/`, `middleware/`, `utils/`, `lib/`, `core/`, `migrations/`

If a **scope** argument was provided, limit scanning to that directory subtree.

### Step 4: Edge Case — Empty Project

If the total source file count is under 3 files (excluding config/README), skip Phase 1 and offer to create template domain files. Use `discover --write` with empty input to create skeleton files.

### Step 5: Edge Case — Large Codebase

If total file count exceeds 500, note this in the Project Profile. Instruct Phase 1 agents to prioritize semantic directories and sample at most 50 representative files each.

### Step 6: Compose the Project Profile

Format the gathered information as a structured summary to be passed verbatim to each Phase 1 agent.

---

## Phase 1: Deep Discovery (5 Parallel Explore Agents)

Launch ALL FIVE agents in a SINGLE message using the Agent tool. Each agent receives the full Project Profile from Phase 0. Each agent MUST use Glob, Grep, and Read to search the codebase — they should NOT guess or hallucinate. Each agent returns structured findings.

If a scope was specified, all agents MUST limit their search to that directory subtree.

### Agent 1: Entity & Model Discovery (Focus: BL)

Search for domain entities, data models, type definitions. Look in models/, domain/, entities/, types/, schemas/, migrations/. Report: entity name, source, type, fields with types/constraints, relationships, enums/states.

### Agent 2: Business Rules & Workflows (Focus: BL)

Search for state transitions, business calculations, validations, invariants, workflow patterns. Check test files for encoded business rules. Report: rule description, type, entities involved, source, code snippet.

### Agent 3: API & Interface Contracts (Focus: BL + GG)

Search for API endpoints, DTOs, schemas, auth patterns, middleware. Report: endpoint/contract name, method/path, request/response shapes, auth requirements, validations, source.

### Agent 4: Infrastructure & Patterns (Focus: PP)

Search for error handling, testing patterns, config, logging, caching, database access, CI/CD, containerization. Report: pattern name, category, description, convention, source, tech/version.

### Agent 5: Constraints & Validations (Focus: GG)

Search for validation decorators, database constraints, immutability patterns, access control, business invariants. Report: target, constraint type, specific rule, source.

---

## Phase 2: Synthesis & Classification (Main Agent)

Wait for ALL five agents to complete. Then:

### Step 1: Collect & Deduplicate

Gather all findings. Merge entities found by multiple agents into richer entries.

### Step 2: Classify Using the Decision Tree

For each finding, apply the CLAUDE.md classification (BL vs PP). GG-type rules go to BL or PP with a `constraint_type` marker.

### Step 3: Detect Inconsistencies & Assign Confidence

Flag contradictory rules, conflicting definitions, unreachable states. Mark each rule as `high` or `low` confidence.

### Step 4: Build Input JSON

Construct the input for `discover --write` with all entities, technology stack, classified rules (using `temp_id` for GG linking), and GG entries.

```json
{
  "entities": [...],
  "technology_stack": [...],
  "rules": [
    { "temp_id": "rule-1", "classification": "BL", "name": "...", ... }
  ],
  "gg_entries": [
    { "table": "business_invariants", "stored_in": "rule-1", "columns": { ... } }
  ]
}
```

---

## Phase 3: Reconciliation & Write (Main Agent + User)

### Step 1: Present Discovery Report

Display summary: files scanned, entities/rules/patterns/constraints found, confidence breakdown, inconsistencies.

### Step 2: Reconciliation Loop (if inconsistencies)

For each inconsistency: present the conflict with source locations, ask user for resolution, apply to the input JSON.

### Step 3: Low-Confidence Review

If low-confidence rules exist, present them grouped by type and ask user to confirm, reclassify, or discard.

### Step 4: Write Domain Files

```bash
domain-tools discover --project-root <project_root> \
  --write --input-json <temp_file> --mode <fresh|incremental>
```

### Step 5: Present Final Summary

Parse the JSON output and present:
- Files written and their locations
- Discovery report file path
- Total rules discovered by category
- Entity count
- Any unresolved items or recommendations

### Step 6: Incremental Diff Summary (if incremental mode)

Compare the `--read-state` output from Step 2 with the new state to show what was added, modified, or potentially obsolete.
