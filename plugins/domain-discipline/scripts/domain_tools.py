# /// script
# requires-python = ">=3.11"
# ///
"""Domain Tools — Programmatic CLI for domain knowledge management.

All 6 subcommands: discover, enhance, prune, query, export, import.
Stdlib only. Designed for `uv run domain_tools.py <subcommand> [args]`.
"""

import argparse
import copy
import json
import os
import sys
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

# ---------------------------------------------------------------------------
# Empty schemas for new projects
# ---------------------------------------------------------------------------

EMPTY_BL = {
    "last_updated": "",
    "entities": [],
    "technology_stack": [],
    "rules": [],
}

EMPTY_PP = {
    "last_updated": "",
    "technology_stack": [],
    "rules": [],
}

EMPTY_GG = {
    "last_updated": "",
    "field_validations": [],
    "business_invariants": [],
    "immutability_rules": [],
    "access_control_rules": [],
    "encapsulation_rules": [],
}

# ---------------------------------------------------------------------------
# GG table mapping
# ---------------------------------------------------------------------------

GG_TABLE_MAP = {
    "field_validation": "field_validations",
    "db_constraint": "field_validations",
    "business_invariant": "business_invariants",
    "immutability": "immutability_rules",
    "access_control": "access_control_rules",
    "encapsulation": "encapsulation_rules",
}

GG_TABLE_FIELDS = {
    "field_validations": ["id", "entity", "field", "constraint", "value", "stored_in"],
    "business_invariants": ["id", "invariant", "entities", "stored_in"],
    "immutability_rules": ["id", "entity", "field", "rule", "stored_in"],
    "access_control_rules": ["id", "scope", "rule", "stored_in"],
    "encapsulation_rules": ["id", "scope", "rule", "stored_in"],
}

# Project root markers
PROJECT_MARKERS = [
    ".git", "package.json", "Cargo.toml", "go.mod", "pyproject.toml",
    "pom.xml", "build.gradle", "Makefile", "composer.json", "Gemfile",
]
PROJECT_MARKER_GLOBS = ["*.sln", "*.csproj"]

# ---------------------------------------------------------------------------
# Shared infrastructure
# ---------------------------------------------------------------------------


def find_project_root(start_dir: str | None = None) -> Path:
    """Walk upward from start_dir looking for project root markers."""
    d = Path(start_dir) if start_dir else Path.cwd()
    d = d.resolve()
    while True:
        for marker in PROJECT_MARKERS:
            if (d / marker).exists():
                return d
        for pattern in PROJECT_MARKER_GLOBS:
            if list(d.glob(pattern)):
                return d
        parent = d.parent
        if parent == d:
            break
        d = parent
    # Fallback to start_dir or cwd
    return Path(start_dir).resolve() if start_dir else Path.cwd().resolve()


def domain_dir(project_root: Path) -> Path:
    return project_root / ".domain"


def bl_path(project_root: Path) -> Path:
    return domain_dir(project_root) / "business_logic.json"


def pp_path(project_root: Path) -> Path:
    return domain_dir(project_root) / "patterns_practices.json"


def gg_path(project_root: Path) -> Path:
    return domain_dir(project_root) / "guidance_guardrails.json"


def load_domain_file(path: Path, empty_schema: dict) -> dict:
    """Load a JSON domain file, returning empty schema if missing."""
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return copy.deepcopy(empty_schema)


def save_domain_file(path: Path, data: dict) -> None:
    """Save a JSON domain file, creating directories as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data["last_updated"] = today()
    with open(path, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def timestamp_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")


def find_max_id(items: list[dict], prefix: str) -> int:
    """Find highest NNN from prefix-NNN IDs in a list of dicts with 'id' field."""
    max_n = 0
    for item in items:
        item_id = item.get("id", "")
        if item_id.upper().startswith(prefix.upper() + "-"):
            try:
                n = int(item_id.split("-", 1)[1])
                max_n = max(max_n, n)
            except (ValueError, IndexError):
                pass
    return max_n


def next_id(current_max: int, prefix: str) -> str:
    return f"{prefix}-{current_max + 1:03d}"


def similarity_score(a: str, b: str) -> float:
    """SequenceMatcher ratio on normalized (lowered, stripped) text."""
    return SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


def output_json(data: dict) -> None:
    json.dump(data, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


def error_exit(message: str) -> None:
    output_json({"status": "error", "message": message})
    sys.exit(1)


def all_gg_items(gg: dict) -> list[dict]:
    """Return all GG entries across all tables with a '_table' annotation."""
    items = []
    for table_name in GG_TABLE_FIELDS:
        for entry in gg.get(table_name, []):
            e = dict(entry)
            e["_table"] = table_name
            items.append(e)
    return items


def find_max_gg_id(gg: dict) -> int:
    """Find highest GG-NNN across all GG tables."""
    max_n = 0
    for table_name in GG_TABLE_FIELDS:
        for entry in gg.get(table_name, []):
            max_n = max(max_n, _parse_id_num(entry.get("id", ""), "GG"))
    return max_n


def _parse_id_num(id_str: str, prefix: str) -> int:
    if id_str.upper().startswith(prefix.upper() + "-"):
        try:
            return int(id_str.split("-", 1)[1])
        except (ValueError, IndexError):
            pass
    return 0


# ---------------------------------------------------------------------------
# Subcommand: export
# ---------------------------------------------------------------------------


def cmd_export(args: argparse.Namespace) -> None:
    root = Path(args.project_root).resolve() if args.project_root else find_project_root()

    pp = load_domain_file(pp_path(root), EMPTY_PP)
    gg = load_domain_file(gg_path(root), EMPTY_GG)

    if not pp.get("rules"):
        error_exit("No PP rules to export.")

    # Filter by --ids if provided
    rules_to_export = pp["rules"]
    if getattr(args, "ids", None):
        id_set = {s.strip() for s in args.ids.split(",")}
        rules_to_export = [r for r in rules_to_export if r["id"] in id_set]
        if not rules_to_export:
            error_exit(f"No PP rules match the provided IDs: {args.ids}")

    # Collect PP rules (strip source/confidence for portability)
    exported_rules = []
    for rule in rules_to_export:
        exported = {
            "id": rule["id"],
            "name": rule.get("name", ""),
            "category": rule.get("category", ""),
            "description": rule.get("description", ""),
            "convention": rule.get("convention", ""),
            "constraint_type": rule.get("constraint_type"),
        }
        exported_rules.append(exported)

    # Collect associated GG rows referencing exported PP rules
    pp_ids = {r["id"] for r in rules_to_export}
    gg_cross = {}
    gg_included = []
    for table_name in GG_TABLE_FIELDS:
        rows = []
        for entry in gg.get(table_name, []):
            if entry.get("stored_in", "") in pp_ids:
                rows.append(entry)
                gg_included.append(entry)
        if rows:
            gg_cross[table_name] = rows

    # Write export file
    exports_dir = root / ".domain" / "exports"
    exports_dir.mkdir(parents=True, exist_ok=True)
    export_file = exports_dir / f"pp-export-{timestamp_str()}.json"

    export_data = {
        "export_metadata": {
            "exported_from": root.name,
            "export_date": today(),
            "source_path": str(root),
            "pp_count": len(exported_rules),
            "gg_count": len(gg_included),
        },
        "rules": exported_rules,
        "gg_cross_references": {
            "field_validations": gg_cross.get("field_validations", []),
            "business_invariants": gg_cross.get("business_invariants", []),
            "immutability_rules": gg_cross.get("immutability_rules", []),
            "access_control_rules": gg_cross.get("access_control_rules", []),
            "encapsulation_rules": gg_cross.get("encapsulation_rules", []),
        },
    }

    with open(export_file, "w") as f:
        json.dump(export_data, f, indent=2, ensure_ascii=False)
        f.write("\n")

    output_json({
        "status": "ok",
        "export_file": str(export_file),
        "pp_count": len(exported_rules),
        "gg_count": len(gg_included),
        "rules_exported": [{"id": r["id"], "name": r["name"]} for r in exported_rules],
        "gg_included": [{"id": e["id"], "table": t}
                        for t in GG_TABLE_FIELDS for e in gg_cross.get(t, [])],
    })


# ---------------------------------------------------------------------------
# Subcommand: query
# ---------------------------------------------------------------------------


def cmd_query(args: argparse.Namespace) -> None:
    root = Path(args.project_root).resolve() if args.project_root else find_project_root()

    bl = load_domain_file(bl_path(root), EMPTY_BL)
    pp = load_domain_file(pp_path(root), EMPTY_PP)
    gg = load_domain_file(gg_path(root), EMPTY_GG)

    # Check if any domain data exists
    has_data = (bl.get("rules") or bl.get("entities") or
                pp.get("rules") or
                any(gg.get(t) for t in GG_TABLE_FIELDS))

    if not has_data:
        error_exit("No domain files found. Run domain:discover or domain:enhance first.")

    # Build unified match list
    matches = []

    def match_rule(rule: dict, source_file: str) -> dict:
        return {**rule, "_source": source_file}

    # Filter logic
    filter_all = args.all
    keywords = [k.lower() for k in args.keywords.split(",")] if args.keywords else []
    ids = [i.strip().upper() for i in args.ids.split(",")] if args.ids else []
    entity_filter = args.entity.lower() if args.entity else None
    ct_filter = args.constraint_type.lower() if args.constraint_type else None
    cat_filter = args.category.lower() if args.category else None

    def rule_matches(rule: dict) -> bool:
        if filter_all:
            return True
        rid = rule.get("id", "").upper()
        if ids and rid in ids:
            return True
        if keywords:
            text = " ".join(str(v) for v in rule.values()).lower()
            if any(k in text for k in keywords):
                return True
        if entity_filter:
            entities = rule.get("entities", [])
            if isinstance(entities, list):
                if any(entity_filter in e.lower() for e in entities):
                    return True
            elif isinstance(entities, str) and entity_filter in entities.lower():
                return True
        if ct_filter and (rule.get("constraint_type") or "").lower() == ct_filter:
            return True
        if cat_filter and rule.get("category", "").lower() == cat_filter:
            return True
        return False

    for rule in bl.get("rules", []):
        if rule_matches(rule):
            matches.append(match_rule(rule, "business_logic.json"))

    for rule in pp.get("rules", []):
        if rule_matches(rule):
            matches.append(match_rule(rule, "patterns_practices.json"))

    # Match entities if relevant
    matched_entities = []
    if filter_all or entity_filter or keywords:
        for ent in bl.get("entities", []):
            name = ent.get("name", "").lower()
            if filter_all:
                matched_entities.append(ent)
            elif entity_filter and entity_filter in name:
                matched_entities.append(ent)
            elif keywords and any(k in name for k in keywords):
                matched_entities.append(ent)

    # Match GG entries
    matched_gg = []
    for table_name in GG_TABLE_FIELDS:
        for entry in gg.get(table_name, []):
            eid = entry.get("id", "").upper()
            if filter_all:
                matched_gg.append({**entry, "_table": table_name})
            elif ids and eid in ids:
                matched_gg.append({**entry, "_table": table_name})
            elif keywords:
                text = " ".join(str(v) for v in entry.values()).lower()
                if any(k in text for k in keywords):
                    matched_gg.append({**entry, "_table": table_name})

    # Stats
    stats = {
        "total_bl": len(bl.get("rules", [])),
        "total_pp": len(pp.get("rules", [])),
        "total_gg": sum(len(gg.get(t, [])) for t in GG_TABLE_FIELDS),
        "total_entities": len(bl.get("entities", [])),
    }

    # Format output
    if args.format == "markdown":
        output = _format_query_markdown(matches, matched_entities, matched_gg, stats, bl, pp, gg)
        print(output)
    else:
        output_json({
            "status": "ok",
            "matches": matches,
            "matched_entities": matched_entities,
            "matched_gg": matched_gg,
            "stats": stats,
        })


def _format_query_markdown(matches, entities, gg_entries, stats, bl, pp, gg) -> str:
    lines = []

    if entities:
        lines.append("## Entities\n")
        for ent in entities:
            lines.append(f"### {ent.get('name', 'Unknown')}")
            lines.append(f"- **Source**: `{ent.get('source', 'N/A')}`")
            lines.append(f"- **Type**: {ent.get('type', 'N/A')}")
            if ent.get("fields"):
                lines.append("")
                lines.append("| Field | Type | Constraints | Notes |")
                lines.append("|-------|------|-------------|-------|")
                for f in ent["fields"]:
                    lines.append(f"| {f.get('field','')} | {f.get('type','')} | {f.get('constraints','')} | {f.get('notes','')} |")
            if ent.get("state_transitions"):
                lines.append(f"\n**State Transitions**: {ent['state_transitions']}")
            if ent.get("relationships"):
                lines.append(f"\n**Relationships**: {', '.join(ent['relationships'])}")
            lines.append("")

    if matches:
        lines.append("## Rules\n")
        for m in matches:
            src = m.get("_source", "")
            lines.append(f"### {m.get('id', '???')}: {m.get('name', m.get('rule', ''))}")
            if m.get("type"):
                lines.append(f"- **Type**: {m['type']}")
            if m.get("category"):
                lines.append(f"- **Category**: {m['category']}")
            if m.get("entities"):
                ents = m["entities"] if isinstance(m["entities"], list) else [m["entities"]]
                lines.append(f"- **Entities**: {', '.join(ents)}")
            if m.get("rule"):
                lines.append(f"- **Rule**: {m['rule']}")
            if m.get("description"):
                lines.append(f"- **Description**: {m['description']}")
            if m.get("convention"):
                lines.append(f"- **Convention**: {m['convention']}")
            if m.get("source"):
                lines.append(f"- **Source**: `{m['source']}`")
            if m.get("confidence"):
                lines.append(f"- **Confidence**: {m['confidence']}")
            if m.get("constraint_type"):
                lines.append(f"- **Constraint Type**: {m['constraint_type']}")
            lines.append(f"- **File**: {src}")
            lines.append("")

    if gg_entries:
        lines.append("## GG Cross-References\n")
        for g in gg_entries:
            table = g.get("_table", "")
            lines.append(f"- **{g.get('id', '???')}** [{table}]: stored_in={g.get('stored_in', 'N/A')}")
            for k, v in g.items():
                if k not in ("id", "_table", "stored_in"):
                    lines.append(f"  - {k}: {v}")
        lines.append("")

    lines.append(f"> **Domain knowledge**: {stats['total_bl']} BL rules, {stats['total_pp']} PP rules, {stats['total_gg']} GG cross-references, {stats['total_entities']} entities")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Subcommand: enhance
# ---------------------------------------------------------------------------


def cmd_enhance(args: argparse.Namespace) -> None:
    root = Path(args.project_root).resolve() if args.project_root else find_project_root()

    # Read input JSON (from file or stdin)
    if args.rules_json:
        with open(args.rules_json) as f:
            input_data = json.load(f)
    else:
        input_data = json.load(sys.stdin)

    rules_to_add = input_data.get("rules", [])
    if not rules_to_add:
        error_exit("No rules provided in input JSON.")

    bl = load_domain_file(bl_path(root), EMPTY_BL)
    pp = load_domain_file(pp_path(root), EMPTY_PP)
    gg = load_domain_file(gg_path(root), EMPTY_GG)

    bl_max = find_max_id(bl.get("rules", []), "BL")
    pp_max = find_max_id(pp.get("rules", []), "PP")
    gg_max = find_max_gg_id(gg)

    rules_added = []
    gg_added = []
    files_modified = set()

    for rule_input in rules_to_add:
        classification = rule_input.get("classification", "BL").upper()

        if classification == "BL":
            bl_max += 1
            rule_id = f"BL-{bl_max:03d}"
            new_rule = {
                "id": rule_id,
                "name": rule_input.get("name", ""),
                "type": rule_input.get("type", ""),
                "entities": rule_input.get("entities", []),
                "rule": rule_input.get("rule", ""),
                "source": rule_input.get("source", ""),
                "confidence": rule_input.get("confidence", "high"),
                "constraint_type": rule_input.get("constraint_type"),
            }
            bl["rules"].append(new_rule)
            rules_added.append({"id": rule_id, "name": new_rule["name"], "classification": "BL"})
            files_modified.add("business_logic.json")
        elif classification == "PP":
            pp_max += 1
            rule_id = f"PP-{pp_max:03d}"
            new_rule = {
                "id": rule_id,
                "name": rule_input.get("name", ""),
                "category": rule_input.get("category", ""),
                "description": rule_input.get("description", ""),
                "convention": rule_input.get("convention", ""),
                "source": rule_input.get("source", ""),
                "confidence": rule_input.get("confidence", "high"),
                "constraint_type": rule_input.get("constraint_type"),
            }
            pp["rules"].append(new_rule)
            rules_added.append({"id": rule_id, "name": new_rule["name"], "classification": "PP"})
            files_modified.add("patterns_practices.json")
        else:
            error_exit(f"Unknown classification: {classification}. Use BL or PP.")

        # Handle GG entries
        for gg_entry in rule_input.get("gg_entries", []):
            table = gg_entry.get("table", "")
            if table not in GG_TABLE_FIELDS:
                continue
            gg_max += 1
            gg_id = f"GG-{gg_max:03d}"
            columns = gg_entry.get("columns", {})
            new_gg = {"id": gg_id, "stored_in": rule_id}
            # Fill expected columns
            for col in GG_TABLE_FIELDS[table]:
                if col in ("id", "stored_in"):
                    continue
                new_gg[col] = columns.get(col, "")
            gg[table].append(new_gg)
            gg_added.append({"id": gg_id, "table": table, "stored_in": rule_id})
            files_modified.add("guidance_guardrails.json")

    # Save modified files
    if "business_logic.json" in files_modified:
        save_domain_file(bl_path(root), bl)
    if "patterns_practices.json" in files_modified:
        save_domain_file(pp_path(root), pp)
    if "guidance_guardrails.json" in files_modified:
        save_domain_file(gg_path(root), gg)

    output_json({
        "status": "ok",
        "rules_added": rules_added,
        "gg_added": gg_added,
        "files_modified": sorted(files_modified),
        "next_ids": {
            "BL": f"BL-{bl_max + 1:03d}",
            "PP": f"PP-{pp_max + 1:03d}",
            "GG": f"GG-{gg_max + 1:03d}",
        },
    })


# ---------------------------------------------------------------------------
# Subcommand: prune
# ---------------------------------------------------------------------------


def cmd_prune(args: argparse.Namespace) -> None:
    root = Path(args.project_root).resolve() if args.project_root else find_project_root()

    bl = load_domain_file(bl_path(root), EMPTY_BL)
    pp = load_domain_file(pp_path(root), EMPTY_PP)
    gg = load_domain_file(gg_path(root), EMPTY_GG)

    has_data = (bl.get("rules") or pp.get("rules") or
                any(gg.get(t) for t in GG_TABLE_FIELDS))
    if not has_data:
        error_exit("No domain files found. Nothing to prune.")

    ids_to_check = [i.strip().upper() for i in args.ids.split(",") if i.strip()]

    if args.analyze:
        _prune_analyze(bl, pp, gg, ids_to_check)
    elif args.apply:
        _prune_apply(root, bl, pp, gg, ids_to_check)
    else:
        error_exit("Must specify --analyze or --apply.")


def _prune_analyze(bl, pp, gg, ids):
    """Analyze which rules would be removed and cascading GG removals."""
    found_rules = []
    not_found = []
    cascading_gg = []
    directly_targeted_gg = []

    # Index rules
    bl_by_id = {r["id"].upper(): {**r, "_source": "business_logic.json"} for r in bl.get("rules", [])}
    pp_by_id = {r["id"].upper(): {**r, "_source": "patterns_practices.json"} for r in pp.get("rules", [])}
    all_gg = all_gg_items(gg)
    gg_by_id = {e["id"].upper(): e for e in all_gg}

    # Separate BL/PP targets from GG targets
    bl_pp_remove_ids = set()

    for rid in ids:
        if rid in bl_by_id:
            found_rules.append(bl_by_id[rid])
            bl_pp_remove_ids.add(rid)
        elif rid in pp_by_id:
            found_rules.append(pp_by_id[rid])
            bl_pp_remove_ids.add(rid)
        elif rid in gg_by_id:
            directly_targeted_gg.append(gg_by_id[rid])
        else:
            not_found.append(rid)

    # Find cascading GG removals (GG entries whose stored_in references a removed BL/PP)
    for entry in all_gg:
        stored_in = entry.get("stored_in", "").upper()
        if stored_in in bl_pp_remove_ids:
            eid = entry["id"].upper()
            # Don't double-count if also directly targeted
            if eid not in {e["id"].upper() for e in directly_targeted_gg}:
                cascading_gg.append(entry)

    # Find related rules (share entities with removed rules but not targeted)
    removed_entities = set()
    for r in found_rules:
        ents = r.get("entities", [])
        if isinstance(ents, list):
            removed_entities.update(e.lower() for e in ents)
        elif isinstance(ents, str):
            removed_entities.add(ents.lower())

    related = []
    all_rules = [(r, "business_logic.json") for r in bl.get("rules", [])] + \
                [(r, "patterns_practices.json") for r in pp.get("rules", [])]
    for r, src in all_rules:
        rid = r.get("id", "").upper()
        if rid in bl_pp_remove_ids or rid in ids:
            continue
        ents = r.get("entities", [])
        if isinstance(ents, str):
            ents = [ents]
        if any(e.lower() in removed_entities for e in ents):
            related.append({**r, "_source": src})

    output_json({
        "status": "ok",
        "rules_to_remove": found_rules,
        "directly_targeted_gg": directly_targeted_gg,
        "cascading_gg": cascading_gg,
        "related_rules": related,
        "not_found": not_found,
    })


def _prune_apply(root, bl, pp, gg, ids):
    """Remove rules and cascading GG entries, save files."""
    ids_set = set(ids)
    files_modified = set()
    removed_rules = []
    removed_gg = []

    # Separate BL/PP IDs from GG IDs
    bl_pp_ids = set()
    gg_ids = set()
    for rid in ids_set:
        if rid.startswith("BL-") or rid.startswith("PP-"):
            bl_pp_ids.add(rid)
        elif rid.startswith("GG-"):
            gg_ids.add(rid)

    # Remove BL rules
    original_bl_count = len(bl.get("rules", []))
    bl["rules"] = [r for r in bl.get("rules", []) if r.get("id", "").upper() not in bl_pp_ids]
    if len(bl["rules"]) < original_bl_count:
        files_modified.add("business_logic.json")
        removed_rules.extend(
            rid for rid in bl_pp_ids if rid.startswith("BL-")
        )

    # Remove PP rules
    original_pp_count = len(pp.get("rules", []))
    pp["rules"] = [r for r in pp.get("rules", []) if r.get("id", "").upper() not in bl_pp_ids]
    if len(pp["rules"]) < original_pp_count:
        files_modified.add("patterns_practices.json")
        removed_rules.extend(
            rid for rid in bl_pp_ids if rid.startswith("PP-")
        )

    # Remove GG entries: directly targeted + cascading
    for table_name in GG_TABLE_FIELDS:
        original = gg.get(table_name, [])
        filtered = []
        for entry in original:
            eid = entry.get("id", "").upper()
            stored_in = entry.get("stored_in", "").upper()
            # Remove if directly targeted or if parent BL/PP was removed
            if eid in gg_ids or stored_in in bl_pp_ids:
                removed_gg.append({"id": entry["id"], "table": table_name, "stored_in": entry.get("stored_in", "")})
            else:
                filtered.append(entry)
        if len(filtered) < len(original):
            gg[table_name] = filtered
            files_modified.add("guidance_guardrails.json")

    # Save modified files
    if "business_logic.json" in files_modified:
        save_domain_file(bl_path(root), bl)
    if "patterns_practices.json" in files_modified:
        save_domain_file(pp_path(root), pp)
    if "guidance_guardrails.json" in files_modified:
        save_domain_file(gg_path(root), gg)

    output_json({
        "status": "ok",
        "removed_rules": removed_rules,
        "removed_gg": removed_gg,
        "files_modified": sorted(files_modified),
    })


# ---------------------------------------------------------------------------
# Subcommand: import
# ---------------------------------------------------------------------------


def cmd_import(args: argparse.Namespace) -> None:
    root = Path(args.project_root).resolve() if args.project_root else find_project_root()

    if not args.input_file:
        error_exit("--input-file is required.")

    input_path = Path(args.input_file)
    if not input_path.is_absolute():
        input_path = root / input_path
    if not input_path.exists():
        error_exit(f"Import file not found: {input_path}")

    with open(input_path) as f:
        export_data = json.load(f)

    # Validate export file
    if "export_metadata" not in export_data or "rules" not in export_data:
        error_exit("Invalid export file: missing 'export_metadata' or 'rules' keys.")

    # Filter by --ids if provided
    if getattr(args, "ids", None):
        id_set = {s.strip() for s in args.ids.split(",")}
        filtered_rules = [r for r in export_data.get("rules", []) if r["id"] in id_set]
        if not filtered_rules:
            error_exit(f"No rules in export file match the provided IDs: {args.ids}")
        export_data = dict(export_data)
        export_data["rules"] = filtered_rules
        # Also filter GG cross-references to only those referencing selected rules
        filtered_gg = {}
        for table_name, entries in export_data.get("gg_cross_references", {}).items():
            filtered_entries = [e for e in entries if e.get("stored_in", "") in id_set]
            if filtered_entries:
                filtered_gg[table_name] = filtered_entries
        export_data["gg_cross_references"] = filtered_gg

    if args.analyze:
        _import_analyze(root, export_data)
    elif args.apply:
        _import_apply(root, export_data, args)
    else:
        error_exit("Must specify --analyze or --apply.")


def _import_analyze(root, export_data):
    """Analyze import: build ID remap, detect duplicates/conflicts."""
    pp = load_domain_file(pp_path(root), EMPTY_PP)
    gg = load_domain_file(gg_path(root), EMPTY_GG)

    existing_rules = pp.get("rules", [])
    imported_rules = export_data.get("rules", [])
    gg_cross = export_data.get("gg_cross_references", {})

    pp_max = find_max_id(existing_rules, "PP")
    gg_max = find_max_gg_id(gg)

    # Build remap and detect duplicates/conflicts
    plan = []
    pp_remap = {}
    new_pp_counter = pp_max

    for imp_rule in imported_rules:
        orig_id = imp_rule["id"]
        classification = "new"
        existing_match = None

        # Compare against existing rules
        for ex_rule in existing_rules:
            name_sim = similarity_score(imp_rule.get("name", ""), ex_rule.get("name", ""))
            content_a = f"{imp_rule.get('description', '')} {imp_rule.get('convention', '')}"
            content_b = f"{ex_rule.get('description', '')} {ex_rule.get('convention', '')}"
            content_sim = similarity_score(content_a, content_b)

            if name_sim >= 0.85:
                if content_sim >= 0.70:
                    classification = "duplicate"
                    existing_match = ex_rule["id"]
                    break
                else:
                    classification = "conflict"
                    existing_match = ex_rule["id"]
                    break

        if classification == "new":
            new_pp_counter += 1
            new_id = f"PP-{new_pp_counter:03d}"
            pp_remap[orig_id] = new_id
        elif classification == "duplicate":
            pp_remap[orig_id] = existing_match  # maps to existing
        elif classification == "conflict":
            new_pp_counter += 1
            new_id = f"PP-{new_pp_counter:03d}"
            pp_remap[orig_id] = new_id  # tentative new ID if keep_both

        plan.append({
            "original_id": orig_id,
            "new_id": pp_remap.get(orig_id, ""),
            "name": imp_rule.get("name", ""),
            "category": imp_rule.get("category", ""),
            "classification": classification,
            "existing_match": existing_match,
            "imported_rule": imp_rule,
            "existing_rule": next((r for r in existing_rules if r.get("id") == existing_match), None) if existing_match else None,
        })

    # Build GG remap
    gg_plan = []
    gg_counter = gg_max
    for table_name in GG_TABLE_FIELDS:
        for entry in gg_cross.get(table_name, []):
            gg_counter += 1
            new_gg_id = f"GG-{gg_counter:03d}"
            orig_stored_in = entry.get("stored_in", "")
            new_stored_in = pp_remap.get(orig_stored_in, orig_stored_in)
            gg_plan.append({
                "original_id": entry.get("id", ""),
                "new_id": new_gg_id,
                "table": table_name,
                "original_stored_in": orig_stored_in,
                "new_stored_in": new_stored_in,
                "entry": entry,
            })

    output_json({
        "status": "ok",
        "import_plan": plan,
        "gg_plan": gg_plan,
        "pp_remap": pp_remap,
        "stats": {
            "total_imported": len(imported_rules),
            "new": sum(1 for p in plan if p["classification"] == "new"),
            "duplicates": sum(1 for p in plan if p["classification"] == "duplicate"),
            "conflicts": sum(1 for p in plan if p["classification"] == "conflict"),
            "gg_entries": len(gg_plan),
        },
    })


def _import_apply(root, export_data, args):
    """Apply import with conflict resolutions."""
    pp = load_domain_file(pp_path(root), EMPTY_PP)
    gg = load_domain_file(gg_path(root), EMPTY_GG)

    # Load decisions
    if args.decisions_json:
        with open(args.decisions_json) as f:
            decisions = json.load(f)
    else:
        decisions = json.load(sys.stdin)

    conflict_resolutions = decisions.get("conflict_resolutions", {})
    skip_rules = set(decisions.get("skip_rules", []))

    existing_rules = pp.get("rules", [])
    imported_rules = export_data.get("rules", [])
    gg_cross = export_data.get("gg_cross_references", {})

    pp_max = find_max_id(existing_rules, "PP")
    gg_max = find_max_gg_id(gg)

    rules_added = []
    gg_added = []
    pp_remap = {}
    files_modified = set()

    for imp_rule in imported_rules:
        orig_id = imp_rule["id"]
        if orig_id in skip_rules:
            continue

        # Detect classification
        classification = "new"
        existing_match_id = None
        existing_match_rule = None

        for ex_rule in existing_rules:
            name_sim = similarity_score(imp_rule.get("name", ""), ex_rule.get("name", ""))
            content_a = f"{imp_rule.get('description', '')} {imp_rule.get('convention', '')}"
            content_b = f"{ex_rule.get('description', '')} {ex_rule.get('convention', '')}"
            content_sim = similarity_score(content_a, content_b)

            if name_sim >= 0.85:
                if content_sim >= 0.70:
                    classification = "duplicate"
                    existing_match_id = ex_rule["id"]
                    existing_match_rule = ex_rule
                    break
                else:
                    classification = "conflict"
                    existing_match_id = ex_rule["id"]
                    existing_match_rule = ex_rule
                    break

        if classification == "duplicate":
            pp_remap[orig_id] = existing_match_id
            continue  # Skip duplicates

        if classification == "conflict":
            resolution = conflict_resolutions.get(orig_id, "keep_existing")
            if resolution == "keep_existing":
                pp_remap[orig_id] = existing_match_id
                continue
            elif resolution == "use_imported":
                # Replace in-place with existing ID
                new_rule = {
                    "id": existing_match_id,
                    "name": imp_rule.get("name", ""),
                    "category": imp_rule.get("category", ""),
                    "description": imp_rule.get("description", ""),
                    "convention": imp_rule.get("convention", ""),
                    "confidence": "high",
                    "constraint_type": imp_rule.get("constraint_type"),
                }
                # Replace existing rule
                pp["rules"] = [new_rule if r["id"] == existing_match_id else r for r in pp["rules"]]
                pp_remap[orig_id] = existing_match_id
                rules_added.append({"id": existing_match_id, "name": new_rule["name"], "status": "replaced"})
                files_modified.add("patterns_practices.json")
                continue
            elif resolution == "keep_both":
                pp_max += 1
                new_id = f"PP-{pp_max:03d}"
                pp_remap[orig_id] = new_id
                # Fall through to add as new
            else:
                pp_remap[orig_id] = existing_match_id
                continue

        if classification == "new" or (classification == "conflict" and conflict_resolutions.get(orig_id) == "keep_both"):
            if classification == "new":
                pp_max += 1
                new_id = f"PP-{pp_max:03d}"
                pp_remap[orig_id] = new_id

            new_id = pp_remap[orig_id]
            new_rule = {
                "id": new_id,
                "name": imp_rule.get("name", ""),
                "category": imp_rule.get("category", ""),
                "description": imp_rule.get("description", ""),
                "convention": imp_rule.get("convention", ""),
                "confidence": "high",
                "constraint_type": imp_rule.get("constraint_type"),
            }
            pp["rules"].append(new_rule)
            status = "kept-both" if classification == "conflict" else "new"
            rules_added.append({"id": new_id, "name": new_rule["name"], "status": status})
            files_modified.add("patterns_practices.json")

    # Add GG cross-references for imported rules
    imported_pp_ids = {r["id"] for r in rules_added}
    remapped_pp_ids = set(pp_remap.values())

    for table_name in GG_TABLE_FIELDS:
        for entry in gg_cross.get(table_name, []):
            orig_stored_in = entry.get("stored_in", "")
            if orig_stored_in in skip_rules:
                continue
            new_stored_in = pp_remap.get(orig_stored_in, orig_stored_in)
            # Only add if the PP rule was actually imported
            if new_stored_in not in {r["id"] for r in rules_added}:
                continue
            gg_max += 1
            new_gg_id = f"GG-{gg_max:03d}"
            new_entry = dict(entry)
            new_entry["id"] = new_gg_id
            new_entry["stored_in"] = new_stored_in
            gg[table_name].append(new_entry)
            gg_added.append({"id": new_gg_id, "table": table_name, "stored_in": new_stored_in})
            files_modified.add("guidance_guardrails.json")

    # Save
    if "patterns_practices.json" in files_modified:
        save_domain_file(pp_path(root), pp)
    if "guidance_guardrails.json" in files_modified:
        save_domain_file(gg_path(root), gg)

    output_json({
        "status": "ok",
        "rules_added": rules_added,
        "gg_added": gg_added,
        "files_modified": sorted(files_modified),
        "pp_remap": pp_remap,
        "next_ids": {
            "PP": f"PP-{pp_max + 1:03d}",
            "GG": f"GG-{gg_max + 1:03d}",
        },
    })


# ---------------------------------------------------------------------------
# Subcommand: discover
# ---------------------------------------------------------------------------


def cmd_discover(args: argparse.Namespace) -> None:
    root = Path(args.project_root).resolve() if args.project_root else find_project_root()

    if args.read_state:
        _discover_read_state(root)
    elif args.write:
        _discover_write(root, args)
    else:
        error_exit("Must specify --read-state or --write.")


def _discover_read_state(root):
    """Return existing domain state and max IDs for incremental mode."""
    bl = load_domain_file(bl_path(root), EMPTY_BL)
    pp = load_domain_file(pp_path(root), EMPTY_PP)
    gg = load_domain_file(gg_path(root), EMPTY_GG)

    output_json({
        "status": "ok",
        "project_root": str(root),
        "domain_dir": str(domain_dir(root)),
        "domain_dir_exists": domain_dir(root).exists(),
        "bl": bl,
        "pp": pp,
        "gg": gg,
        "max_ids": {
            "BL": find_max_id(bl.get("rules", []), "BL"),
            "PP": find_max_id(pp.get("rules", []), "PP"),
            "GG": find_max_gg_id(gg),
        },
        "stats": {
            "entities": len(bl.get("entities", [])),
            "bl_rules": len(bl.get("rules", [])),
            "pp_rules": len(pp.get("rules", [])),
            "gg_entries": sum(len(gg.get(t, [])) for t in GG_TABLE_FIELDS),
        },
    })


def _discover_write(root, args):
    """Write agent-prepared content to domain files."""
    if args.input_json:
        with open(args.input_json) as f:
            input_data = json.load(f)
    else:
        input_data = json.load(sys.stdin)

    mode = args.mode or "fresh"

    if mode == "fresh":
        bl = copy.deepcopy(EMPTY_BL)
        pp = copy.deepcopy(EMPTY_PP)
        gg = copy.deepcopy(EMPTY_GG)
    else:
        bl = load_domain_file(bl_path(root), EMPTY_BL)
        pp = load_domain_file(pp_path(root), EMPTY_PP)
        gg = load_domain_file(gg_path(root), EMPTY_GG)

    bl_max = find_max_id(bl.get("rules", []), "BL")
    pp_max = find_max_id(pp.get("rules", []), "PP")
    gg_max = find_max_gg_id(gg)

    # Process entities
    entities_added = 0
    for ent in input_data.get("entities", []):
        # Check for existing entity by name in incremental mode
        if mode == "incremental":
            existing = [e for e in bl["entities"] if e.get("name", "").lower() == ent.get("name", "").lower()]
            if existing:
                # Update existing entity
                idx = bl["entities"].index(existing[0])
                bl["entities"][idx] = ent
                entities_added += 1
                continue
        bl["entities"].append(ent)
        entities_added += 1

    # Process technology stack
    for tech in input_data.get("technology_stack", []):
        target = tech.get("target", "pp")  # default to PP
        if target == "bl":
            if not any(t.get("technology") == tech.get("technology") for t in bl.get("technology_stack", [])):
                bl.setdefault("technology_stack", []).append({
                    k: v for k, v in tech.items() if k != "target"
                })
        else:
            if not any(t.get("technology") == tech.get("technology") for t in pp.get("technology_stack", [])):
                pp.setdefault("technology_stack", []).append({
                    k: v for k, v in tech.items() if k != "target"
                })

    # Process classified rules
    rules_added = []
    id_map = {}  # temp_id -> assigned_id for GG references

    for rule_input in input_data.get("rules", []):
        classification = rule_input.get("classification", "BL").upper()
        temp_id = rule_input.get("temp_id", "")

        if classification == "BL":
            bl_max += 1
            rule_id = f"BL-{bl_max:03d}"
            new_rule = {
                "id": rule_id,
                "name": rule_input.get("name", ""),
                "type": rule_input.get("type", ""),
                "entities": rule_input.get("entities", []),
                "rule": rule_input.get("rule", ""),
                "source": rule_input.get("source", ""),
                "confidence": rule_input.get("confidence", "high"),
                "constraint_type": rule_input.get("constraint_type"),
            }
            bl["rules"].append(new_rule)
            rules_added.append({"id": rule_id, "name": new_rule["name"], "classification": "BL"})
        elif classification == "PP":
            pp_max += 1
            rule_id = f"PP-{pp_max:03d}"
            new_rule = {
                "id": rule_id,
                "name": rule_input.get("name", ""),
                "category": rule_input.get("category", ""),
                "description": rule_input.get("description", ""),
                "convention": rule_input.get("convention", ""),
                "source": rule_input.get("source", ""),
                "confidence": rule_input.get("confidence", "high"),
                "constraint_type": rule_input.get("constraint_type"),
            }
            pp["rules"].append(new_rule)
            rules_added.append({"id": rule_id, "name": new_rule["name"], "classification": "PP"})
        else:
            continue

        if temp_id:
            id_map[temp_id] = rule_id

    # Process GG entries
    gg_added = []
    for gg_entry in input_data.get("gg_entries", []):
        table = gg_entry.get("table", "")
        if table not in GG_TABLE_FIELDS:
            continue
        gg_max += 1
        gg_id = f"GG-{gg_max:03d}"
        columns = gg_entry.get("columns", {})
        # Resolve stored_in from temp_id if needed
        stored_in = gg_entry.get("stored_in", "")
        if stored_in in id_map:
            stored_in = id_map[stored_in]
        new_gg = {"id": gg_id, "stored_in": stored_in}
        for col in GG_TABLE_FIELDS[table]:
            if col in ("id", "stored_in"):
                continue
            new_gg[col] = columns.get(col, "")
        gg[table].append(new_gg)
        gg_added.append({"id": gg_id, "table": table, "stored_in": stored_in})

    # Save all three files
    save_domain_file(bl_path(root), bl)
    save_domain_file(pp_path(root), pp)
    save_domain_file(gg_path(root), gg)

    # Write discovery report
    report = {
        "discovery_date": today(),
        "project_root": str(root),
        "mode": mode,
        "entities_added": entities_added,
        "rules_added": rules_added,
        "gg_added": gg_added,
        "id_map": id_map,
        "final_ids": {
            "BL": f"BL-{bl_max:03d}" if bl_max > 0 else "none",
            "PP": f"PP-{pp_max:03d}" if pp_max > 0 else "none",
            "GG": f"GG-{gg_max:03d}" if gg_max > 0 else "none",
        },
        "stats": {
            "entities": len(bl.get("entities", [])),
            "bl_rules": len(bl.get("rules", [])),
            "pp_rules": len(pp.get("rules", [])),
            "gg_entries": sum(len(gg.get(t, [])) for t in GG_TABLE_FIELDS),
        },
    }

    reports_dir = root / ".domain" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_file = reports_dir / f"domain-discover-{timestamp_str()}.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")

    output_json({
        "status": "ok",
        "report_file": str(report_file),
        **report,
    })


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="domain_tools",
        description="Programmatic domain knowledge management CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # export
    p_export = sub.add_parser("export", help="Export PP rules and GG cross-references")
    p_export.add_argument("--project-root", help="Project root path (auto-detected if omitted)")
    p_export.add_argument("--ids", help="Comma-separated PP rule IDs to export (exports all if omitted)")

    # query
    p_query = sub.add_parser("query", help="Query domain knowledge")
    p_query.add_argument("--project-root", help="Project root path")
    p_query.add_argument("--keywords", help="Comma-separated keywords to search")
    p_query.add_argument("--ids", help="Comma-separated rule IDs to look up")
    p_query.add_argument("--entity", help="Filter by entity name")
    p_query.add_argument("--constraint-type", help="Filter by constraint type")
    p_query.add_argument("--category", help="Filter by PP category")
    p_query.add_argument("--all", action="store_true", help="Return all rules")
    p_query.add_argument("--format", choices=["json", "markdown"], default="json",
                         help="Output format (default: json)")

    # enhance
    p_enhance = sub.add_parser("enhance", help="Add classified rules to domain files")
    p_enhance.add_argument("--project-root", help="Project root path")
    p_enhance.add_argument("--rules-json", help="Path to JSON file with rules (or use stdin)")

    # prune
    p_prune = sub.add_parser("prune", help="Remove rules by ID")
    p_prune.add_argument("--project-root", help="Project root path")
    p_prune.add_argument("--ids", required=True, help="Comma-separated rule IDs to remove")
    p_prune.add_argument("--analyze", action="store_true", help="Analyze removal impact")
    p_prune.add_argument("--apply", action="store_true", help="Apply removal")

    # import
    p_import = sub.add_parser("import", help="Import rules from export file")
    p_import.add_argument("--project-root", help="Project root path")
    p_import.add_argument("--input-file", required=True, help="Path to export JSON file")
    p_import.add_argument("--analyze", action="store_true", help="Analyze import plan")
    p_import.add_argument("--apply", action="store_true", help="Apply import with decisions")
    p_import.add_argument("--decisions-json", help="Path to decisions JSON (or use stdin)")
    p_import.add_argument("--ids", help="Comma-separated rule IDs to import from export file (imports all if omitted)")

    # discover
    p_discover = sub.add_parser("discover", help="Discover domain knowledge from codebase")
    p_discover.add_argument("--project-root", help="Project root path")
    p_discover.add_argument("--read-state", action="store_true", help="Read existing state and max IDs")
    p_discover.add_argument("--write", action="store_true", help="Write agent-prepared content")
    p_discover.add_argument("--input-json", help="Path to input JSON (or use stdin)")
    p_discover.add_argument("--mode", choices=["fresh", "incremental"], help="Discovery mode")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    try:
        if args.command == "export":
            cmd_export(args)
        elif args.command == "query":
            cmd_query(args)
        elif args.command == "enhance":
            cmd_enhance(args)
        elif args.command == "prune":
            cmd_prune(args)
        elif args.command == "import":
            cmd_import(args)
        elif args.command == "discover":
            cmd_discover(args)
    except json.JSONDecodeError as e:
        error_exit(f"Invalid JSON input: {e}")
    except Exception as e:
        error_exit(f"Unexpected error: {e}")


if __name__ == "__main__":
    main()
