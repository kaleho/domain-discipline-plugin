# Domain Import: Import PP Rules and GG Cross-References from Export File

Import Patterns & Practices (PP) rules and their associated Guidance & Guardrails (GG) cross-references from an export file into the current project. Handles ID renumbering, duplicate detection, and conflict resolution. Supports importing all rules or a selective subset via IDs or natural language.

**Arguments**: `$ARGUMENTS` = path to the export JSON file, optionally followed by rule IDs or natural language description for selective import

---

## Workflow

### Step 1: Locate Project Root

Starting from the current working directory, find the project root by looking for markers: `.git`, `package.json`, `Cargo.toml`, `go.mod`, `pyproject.toml`, `pom.xml`, `build.gradle`, `Makefile`, `composer.json`, `Gemfile`, `*.sln`, `*.csproj`. Walk upward if needed. If none found, use the current working directory as root.

### Step 2: Parse Arguments

Extract the file path (first argument) and any selector from `$ARGUMENTS`:

- **File path only** (e.g., `.domain/exports/pp-export-...json`): Import all rules → go to Step 3
- **File path + comma-separated IDs** (e.g., `.domain/exports/pp-export-...json PP-001,PP-003` — tokens starting with `PP-`): Selective import by ID → go to Step 3 with `--ids`
- **File path + natural language** (e.g., `.domain/exports/pp-export-...json the auth rules`): Resolve to IDs → go to Step 2b

### Step 2b: Resolve Natural Language to IDs from Export File

1. Read the export file and extract its `rules` array
2. Search the rules for matches against the natural language description (match against name, category, description, convention fields)
3. If no rules match, report "No rules in the export file match your description" and stop
4. Present matched rules to the user:

   **I found these rules in the export file matching your description:**

   | ID | Name | Category |
   |----|------|----------|
   | [matched rules] |

   **Import only these rules? [yes / no / modify]**

   - **"no"**: Stop. Report "Import cancelled."
   - **"modify"**: User adjusts selection. Re-present and ask again.
   - **"yes"**: Proceed to Step 3 with the confirmed IDs

### Step 3: Analyze Import (Phase 1)

```bash
# Import all rules from file:
domain-tools import --project-root <project_root> \
  --analyze --input-file <file_path>

# Selective import by IDs:
domain-tools import --project-root <project_root> \
  --analyze --input-file <file_path> --ids <comma_separated_ids>
```

If `"status": "error"`, display the error message and stop.

### Step 4: Present Import Plan

Parse the analysis output and present:

**Rules to Import (New)**:

| Import ID | New ID | Rule Name | Category |
|-----------|--------|-----------|----------|
| [from import_plan where classification=new] |

**Duplicates Detected (Will Skip)**:

| Import ID | Existing ID | Rule Name |
|-----------|-------------|-----------|
| [from import_plan where classification=duplicate] |

**Conflicts (Same Name, Different Content)**:

For each conflict, show a side-by-side comparison:
```
Existing [existing ID]: [description + convention]
Imported [import ID]: [description + convention]
```
Options per conflict: **keep existing** | **use imported** | **keep both**

**GG Cross-References to Add**:

| Import GG ID | New GG ID | Table | References (remapped) |
|--------------|-----------|-------|----------------------|
| [from gg_plan] |

### Step 5: Get User Approval

> **Proceed with import? [yes / no / modify]**

- **"no"**: Stop. Report "Import cancelled. No changes made."
- **"modify"**: User adjusts the plan. Re-present and ask again.
- **"yes"**: Proceed to Step 6, collecting conflict resolutions if any.

### Step 6: Build Decisions JSON

From user responses, construct:
```json
{
  "conflict_resolutions": { "PP-002": "keep_existing|use_imported|keep_both" },
  "skip_rules": ["PP-005"]
}
```

Write to a temp file.

### Step 7: Apply Import (Phase 2)

```bash
# Import all:
domain-tools import --project-root <project_root> \
  --apply --input-file <file_path> --decisions-json <temp_file>

# Selective import by IDs:
domain-tools import --project-root <project_root> \
  --apply --input-file <file_path> --decisions-json <temp_file> --ids <comma_separated_ids>
```

### Step 8: Present Results

Parse the JSON output and present:

- **Rules Imported**: list with new IDs and status (new/replaced/kept-both)
- **Rules Skipped**: duplicates
- **GG Cross-References Added**: list
- **Files Modified**: list from output
- **ID Remapping Summary**: original → new ID mapping
- **Next Available IDs**: from output
