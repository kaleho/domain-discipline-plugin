# Domain Query: Search Domain Knowledge with Natural Language

Search and retrieve domain rules using natural language queries. Returns matching rules from `.domain/` JSON files with full context, cross-references, and related rules.

**Arguments**: `$ARGUMENTS` = natural language query (e.g., "what are the rules about orders?", "how do we handle caching?", "what constraints exist on email fields?")

---

## Workflow

### Step 1: Locate Project Root

Starting from the current working directory, find the project root by looking for markers: `.git`, `package.json`, `Cargo.toml`, `go.mod`, `pyproject.toml`, `pom.xml`, `build.gradle`, `Makefile`, `composer.json`, `Gemfile`, `*.sln`, `*.csproj`. Walk upward if needed. If none found, use the current working directory as root.

### Step 2: Interpret the Query

Analyze `$ARGUMENTS` to determine what the user is looking for and translate it into CLI flags:

- **Entity queries** ("what do we know about Orders?") → `--entity Order`
- **Concept queries** ("caching rules") → `--keywords caching`
- **Constraint queries** ("what validations exist?") → `--constraint-type field_validation`
- **ID queries** ("what is BL-003?") → `--ids BL-003`
- **Category queries** ("auth patterns") → `--category auth`
- **Broad queries** ("show everything", "list all rules") → `--all`
- **Multiple criteria** → combine flags as appropriate

### Step 3: Run Query

For human-readable output:
```bash
domain-tools query --project-root <project_root> <flags> --format markdown
```

For programmatic use (if you need to process results further):
```bash
domain-tools query --project-root <project_root> <flags> --format json
```

### Step 4: Present Results

**If using `--format markdown`**: display the output directly — it is already formatted.

**If using `--format json`**: parse the JSON and present:
- For ≤5 matches: show each rule in full detail with GG cross-references and related rules
- For >5 matches: show a summary table, then offer to show details for specific IDs

**If `"status": "error"`**: display the error message and suggest running `/domain:discover` or `/domain:enhance`.

**No results**: suggest broader terms, list available entities and categories from the stats.

### Always Include: Domain Stats Footer

At the end of every query result, include stats from the response:

> **Domain knowledge**: [N] BL rules, [M] PP rules, [K] GG cross-references | [E] entities
