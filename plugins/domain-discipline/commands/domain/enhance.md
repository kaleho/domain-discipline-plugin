# Domain Enhance: Add Domain Rules from Natural Language

Parse natural language text describing domain rules, classify them, assign IDs, and append to the correct `.domain/` JSON files. This complements `domain:discover` (bulk extraction) by enabling targeted, declarative rule addition.

**Arguments**: `$ARGUMENTS` = free-form text describing one or more domain rules

---

## Workflow

### Step 1: Locate Project Root

Starting from the current working directory, find the project root by looking for markers: `.git`, `package.json`, `Cargo.toml`, `go.mod`, `pyproject.toml`, `pom.xml`, `build.gradle`, `Makefile`, `composer.json`, `Gemfile`, `*.sln`, `*.csproj`. Walk upward if needed. If none found, use the current working directory as root.

### Step 2: Extract Discrete Rules

Parse `$ARGUMENTS` to extract individual, discrete rules:
- Split compound statements into separate logical units (e.g., "We use Redis for caching with 5-min TTL. Email fields must match RFC 5322." becomes two rules)
- Keep logically connected statements together (e.g., "Orders cannot be cancelled after shipping and must notify the customer" is one rule with two aspects)
- Each rule should be a self-contained, actionable statement

### Step 3: Classify Each Rule

Apply the CLAUDE.md classification decision tree to each extracted rule:

1. **Is it about a specific business entity or process?** → `BL` (business_logic)
2. **Is it about technology/framework/infrastructure?** → `PP` (patterns_practices)
3. **Is it a general coding practice?** → `PP` (patterns_practices)
4. **Uncertain?** → Default to `BL`

### Step 4: Identify GG Cross-References

For each rule, determine if it has a constraint type that warrants a GG cross-reference entry:
- `field_validation` → `field_validations` table
- `db_constraint` → `field_validations` table
- `business_invariant` → `business_invariants` table
- `immutability` → `immutability_rules` table
- `access_control` → `access_control_rules` table
- `encapsulation` → `encapsulation_rules` table

### Step 5: Build Input JSON

Construct the input JSON for the script. For BL rules:
```json
{
  "classification": "BL",
  "name": "Rule Name",
  "type": "calculation|state_transition|validation|invariant|workflow",
  "entities": ["Entity1", "Entity2"],
  "rule": "The rule description",
  "source": "",
  "confidence": "high",
  "constraint_type": "business_invariant",
  "gg_entries": [{
    "table": "business_invariants",
    "columns": { "invariant": "...", "entities": ["..."] }
  }]
}
```

For PP rules:
```json
{
  "classification": "PP",
  "name": "Pattern Name",
  "category": "error_handling|auth|data_access|caching|testing|config|logging|ci_cd|containerization|messaging",
  "description": "How it works",
  "convention": "What to follow",
  "source": "",
  "confidence": "high",
  "constraint_type": null,
  "gg_entries": []
}
```

### Step 6: Run Enhance

Write the input JSON to a temp file and call:
```bash
domain-tools enhance --project-root <project_root> --rules-json <temp_file>
```

### Step 7: Present Results

Parse the JSON output and present a summary:

**Rules Added**:

| ID | Rule | Classification | Constraint Type | File |
|----|------|---------------|-----------------|------|
| BL-NNN | [rule summary] | Business Logic | [if applicable] | business_logic.json |

**GG Cross-References Added**:

| GG ID | Constraint Type | Table | References |
|-------|----------------|-------|------------|
| GG-NNN | [type] | [table name] | BL-NNN or PP-NNN |

**Files Modified**: list from output

**Next Available IDs**: from output
