# Domain Export: Export Portable PP Rules and Associated GG Cross-References

Export Patterns & Practices (PP) rules and their associated Guidance & Guardrails (GG) cross-references to a portable JSON file for import into other projects. Supports exporting all rules, specific IDs, or natural language selection.

**Arguments**: `$ARGUMENTS` = optional — no arguments exports all; comma-separated IDs (e.g., `PP-001,PP-003`) exports those; natural language (e.g., "the caching rules") resolves to matching PP rules

---

## Workflow

### Step 1: Locate Project Root

Starting from the current working directory, find the project root by looking for markers: `.git`, `package.json`, `Cargo.toml`, `go.mod`, `pyproject.toml`, `pom.xml`, `build.gradle`, `Makefile`, `composer.json`, `Gemfile`, `*.sln`, `*.csproj`. Walk upward if needed. If none found, use the current working directory as root.

### Step 2: Parse Arguments

Examine `$ARGUMENTS` to determine export mode:

- **No arguments** (empty/blank): Export all PP rules → go to Step 4
- **Comma-separated IDs** (matches pattern like `PP-001,PP-003` — all tokens start with `PP-`): Export those specific rules → go to Step 4 with `--ids`
- **Natural language** (anything else, e.g., "the caching rules", "auth patterns"): Resolve to IDs → go to Step 3

### Step 3: Resolve Natural Language to IDs

1. Extract keywords from the natural language description
2. Query for matching PP rules:
   ```bash
   domain-tools query --project-root <project_root> --keywords "<extracted_keywords>" --format json
   ```
3. Filter results to only PP rules (ignore any BL matches)
4. If no PP rules match, report "No PP rules found matching your description" and stop
5. Present matched rules to the user:

   **I found these PP rules matching "$ARGUMENTS":**

   | ID | Name | Category |
   |----|------|----------|
   | [matched PP rules] |

   **Export these rules? [yes / no / modify]**

   - **"no"**: Stop. Report "Export cancelled."
   - **"modify"**: User adjusts selection. Re-present and ask again.
   - **"yes"**: Proceed to Step 4 with the confirmed IDs

### Step 4: Run Export

```bash
# No arguments — export all:
domain-tools export --project-root <project_root>

# With specific IDs (from Step 2 or Step 3):
domain-tools export --project-root <project_root> --ids <comma_separated_ids>
```

### Step 5: Present Results

Parse the JSON output and present to the user:

- **Export file**: full path to the generated export file
- **PP rules exported**: count and list (ID + name)
- **GG cross-references included**: count and list (ID + table)

If the output has `"status": "error"`, display the error message and stop.

### Next Steps

> You can hand-edit the export file before importing into another project.
> To import: run `/domain:import <path-to-export-file>` in the target project.
