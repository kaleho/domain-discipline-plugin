# Domain Prune: Remove Domain Rules by ID or Description

Remove domain rules from `.domain/` JSON files by ID (e.g., `BL-003, PP-001`) or by natural language description (e.g., `remove rules about caching`). Always presents an impact analysis and requires explicit user approval before making changes.

**Arguments**: `$ARGUMENTS` = rule IDs (comma-separated) and/or natural language description of rules to remove

---

## Workflow

### Step 1: Locate Project Root

Starting from the current working directory, find the project root by looking for markers: `.git`, `package.json`, `Cargo.toml`, `go.mod`, `pyproject.toml`, `pom.xml`, `build.gradle`, `Makefile`, `composer.json`, `Gemfile`, `*.sln`, `*.csproj`. Walk upward if needed. If none found, use the current working directory as root.

### Step 2: Determine Input Type

Parse `$ARGUMENTS` to identify:
- **ID-based inputs**: tokens matching `BL-NNN`, `PP-NNN`, or `GG-NNN` (case-insensitive)
- **Description-based inputs**: any remaining free-form text after extracting IDs

### Step 3: Handle Description-Based Input

If the input contains description text (not just IDs):
1. Run a query to find matching rules:
   ```bash
   domain-tools query --project-root <project_root> --keywords "<extracted keywords>" --format json
   ```
2. Present the matches to the user and ask them to confirm which IDs to remove
3. Combine confirmed IDs with any directly-specified IDs

### Step 4: Analyze Impact (Phase 1)

```bash
domain-tools prune --project-root <project_root> --analyze --ids <comma-separated-ids>
```

Present the analysis to the user:

**Rules to Remove**:

| ID | Rule Name | File |
|----|-----------|------|
| [matched rules from output] |

**Cascading GG Removals** (automatic — these GG entries reference removed BL/PP rules):

| GG ID | Table | References |
|-------|-------|------------|
| [cascading entries] |

**Potentially Related Rules** (NOT removed, for awareness):

| ID | Rule Name |
|----|-----------|
| [related rules] |

**IDs Not Found**: [list if any]

### Step 5: Get User Approval

> **Proceed with removal? [yes / no / modify selection]**

- **"no"**: Stop. Report "No rules were removed."
- **"modify"**: Ask which IDs to add or remove, re-run `--analyze` with updated set
- **"yes"**: Proceed to Step 6

### Step 6: Apply Removal (Phase 2)

Build the full ID list: all BL/PP IDs to remove + any directly-targeted GG IDs.

```bash
domain-tools prune --project-root <project_root> --apply --ids <all-ids>
```

### Step 7: Present Results

Parse the JSON output and present:

- **Rules Removed**: list with IDs and names
- **GG Cross-References Cleaned Up**: list of removed GG entries
- **Files Modified**: list from output

> IDs are not renumbered. New rules will use the next ID after the current highest.
