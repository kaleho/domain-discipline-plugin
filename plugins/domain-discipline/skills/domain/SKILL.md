---
name: domain
description: >-
  Domain knowledge tooling — capture, query, and maintain a project's Business Logic (BL),
  Patterns & Practices (PP), and Guidance & Guardrails (GG) rules. Use when the user wants to
  discover/enhance/query/prune/export/import domain rules, references the .domain/ knowledge base,
  or asks what rules/constraints already exist for an entity or feature. Backed by the pure-stdlib
  `domain-tools` CLI; the agent handles classification and approval, the CLI handles all file writes.
---

# Domain Tools — Skill Reference

Programmatic CLI for deterministic domain knowledge management. All mechanical file operations (parsing, ID assignment, file writing) go through this script. The agent handles fuzzy/interactive work (NLP classification, user approval, codebase scanning).

## Invocation

```
domain-tools <subcommand> [args]
```

All output is JSON on stdout. Errors return `{"status": "error", "message": "..."}` with exit code 1.

## Storage Format

Domain files are JSON, stored at `<project_root>/.domain/`:
- `business_logic.json` — entities, technology_stack, rules (BL-NNN)
- `patterns_practices.json` — technology_stack, rules (PP-NNN)
- `guidance_guardrails.json` — field_validations, business_invariants, immutability_rules, access_control_rules, encapsulation_rules (GG-NNN)

---

## Subcommands

### 1. `export` — Export PP rules + associated GG (fully mechanical)

```
domain-tools export --project-root <path> \
  [--ids PP-001,PP-003]
```

Reads `patterns_practices.json`, collects associated GG rows, writes `.domain/exports/pp-export-<timestamp>.json`.
When `--ids` is provided, only exports the specified PP rules and their associated GG rows. When omitted, exports all PP rules.

**Output**: `{ status, export_file, pp_count, gg_count, rules_exported, gg_included }`

### 2. `query` — Search domain knowledge (single-phase)

```
domain-tools query --project-root <path> \
  [--keywords "cache,redis"] [--ids BL-001,PP-002] [--entity Order] \
  [--constraint-type business_invariant] [--category caching] \
  [--all] [--format json|markdown]
```

Agent translates natural language into flags. `--format markdown` renders human-readable output.

**Output**: `{ status, matches, matched_entities, matched_gg, stats }`

### 3. `enhance` — Add classified rules (single-phase)

```
domain-tools enhance --project-root <path> \
  --rules-json <file>  # or pipe JSON to stdin
```

Agent classifies rules and produces input JSON. Script assigns IDs, appends, saves.

**Input JSON format**:
```json
{
  "rules": [{
    "classification": "BL",
    "name": "Order Cancellation Window",
    "type": "state_transition",
    "entities": ["Order"],
    "rule": "Orders cannot be cancelled after shipping",
    "source": "src/services/order.py:45",
    "confidence": "high",
    "constraint_type": "business_invariant",
    "gg_entries": [{
      "table": "business_invariants",
      "columns": { "invariant": "Orders cannot be cancelled after shipping", "entities": ["Order"] }
    }]
  }]
}
```

For PP rules, use fields: `name`, `category`, `description`, `convention`, `source`, `confidence`, `constraint_type`.

**Output**: `{ status, rules_added, gg_added, files_modified, next_ids }`

### 4. `prune` — Remove rules by ID (two-phase)

**Phase 1 — Analyze:**
```
domain-tools prune --project-root <path> \
  --analyze --ids BL-003,PP-001
```
Returns rules to remove, cascading GG removals, related rules (informational).

**Phase 2 — Apply:**
```
domain-tools prune --project-root <path> \
  --apply --ids BL-003,PP-001,GG-002
```
Include all IDs to remove (BL/PP targets + any additional GG IDs). Cascading GG removals happen automatically for removed BL/PP parents.

### 5. `import` — Import from export file (two-phase)

**Phase 1 — Analyze:**
```
domain-tools import --project-root <path> \
  --analyze --input-file <export.json> [--ids PP-001,PP-003]
```
Returns import plan with duplicate/conflict detection:
- name similarity ≥ 0.85 + content similarity ≥ 0.70 = **duplicate** (skip)
- name similarity ≥ 0.85 + content similarity < 0.70 = **conflict** (needs resolution)

When `--ids` is provided, only the specified rules (and their associated GG rows) from the export file are analyzed/imported. When omitted, all rules are processed.

**Phase 2 — Apply:**
```
domain-tools import --project-root <path> \
  --apply --input-file <export.json> --decisions-json <file> [--ids PP-001,PP-003]
```

**Decisions JSON**:
```json
{
  "conflict_resolutions": { "PP-002": "keep_existing|use_imported|keep_both" },
  "skip_rules": ["PP-005"]
}
```

### 6. `discover` — Discover domain knowledge (two-phase)

**Phase 1 — Read state:**
```
domain-tools discover --project-root <path> --read-state
```
Returns existing rules, entities, max IDs for incremental mode context.

**Phase 2 — Write:**
```
domain-tools discover --project-root <path> \
  --write --input-json <file> [--mode fresh|incremental]  # or pipe to stdin
```

Agent scans the codebase, classifies findings, and prepares structured JSON. Script assigns all IDs, writes all 3 domain files + discovery report.

**Input JSON format**:
```json
{
  "entities": [
    {
      "name": "Order",
      "source": "src/models/order.py:15",
      "type": "class",
      "fields": [{ "field": "id", "type": "UUID", "constraints": "primary key", "notes": "" }],
      "state_transitions": "pending -> approved -> shipped",
      "relationships": ["belongs_to Customer"]
    }
  ],
  "technology_stack": [
    { "layer": "Backend", "technology": "FastAPI", "version": "0.104", "target": "pp" }
  ],
  "rules": [
    {
      "temp_id": "rule-1",
      "classification": "BL",
      "name": "Order Cancellation",
      "type": "state_transition",
      "entities": ["Order"],
      "rule": "Cannot cancel after shipping",
      "source": "src/services/order.py:45",
      "confidence": "high",
      "constraint_type": "business_invariant"
    }
  ],
  "gg_entries": [
    {
      "table": "business_invariants",
      "stored_in": "rule-1",
      "columns": { "invariant": "Cannot cancel after shipping", "entities": ["Order"] }
    }
  ]
}
```

Use `temp_id` on rules and `stored_in` on GG entries to link them — the script resolves to assigned IDs.

---

## Agent Workflow Patterns

### For `/domain:enhance <text>`
1. Parse user text into discrete rules
2. Classify each rule (BL/PP) using the classification decision tree
3. Identify constraint types for GG cross-references
4. Build the input JSON
5. Call `enhance --rules-json` or pipe to stdin
6. Present results from JSON output

### For `/domain:prune <ids or description>`
1. If description-based, search rules and translate to IDs
2. Call `prune --analyze --ids ...` — show results to user
3. Get user approval
4. Call `prune --apply --ids ...` with approved set

### For `/domain:import <file> [selector]`
1. If NL selector provided: read export file, match rules, confirm subset with user
2. Call `import --analyze --input-file ...` (with `--ids` if selective) — show plan to user
3. For conflicts, present side-by-side and get resolution
4. Call `import --apply` with decisions JSON (with `--ids` if selective)

### For `/domain:discover [mode] [scope]`
1. Call `discover --read-state` (if incremental)
2. Agent scans codebase (Phase 0 + Phase 1 with Explore subagents)
3. Agent classifies, deduplicates, assigns confidence
4. Build input JSON with temp_ids
5. Call `discover --write --input-json ...`
6. Present results and handle reconciliation

### For `/domain:query <question>`
1. Translate NL into filter flags (keywords, entity, constraint-type, etc.)
2. Call `query` with appropriate flags
3. Present `--format markdown` output or format JSON results

### For `/domain:export [selector]`
1. If NL selector provided: query for matching PP rules, confirm subset with user
2. If IDs provided: use directly
3. Call `export --project-root ...` (with `--ids` if selective)
4. Present results to user
