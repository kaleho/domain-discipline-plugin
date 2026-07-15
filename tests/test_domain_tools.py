"""Tests for domain_tools.py — all subcommands and helpers."""

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import domain_tools
from conftest import (
    EMPTY_BL,
    EMPTY_GG,
    EMPTY_PP,
    SEED_BL,
    SEED_GG,
    SEED_PP,
    TOOL_PATH,
    make_namespace,
)


# ===================================================================
# P2: Helper function unit tests
# ===================================================================


class TestFindMaxId:
    def test_empty_list(self):
        assert domain_tools.find_max_id([], "BL") == 0

    def test_normal(self):
        items = [{"id": "BL-001"}, {"id": "BL-005"}, {"id": "BL-003"}]
        assert domain_tools.find_max_id(items, "BL") == 5

    def test_mixed_prefixes(self):
        items = [{"id": "BL-002"}, {"id": "PP-010"}, {"id": "BL-007"}]
        assert domain_tools.find_max_id(items, "BL") == 7
        assert domain_tools.find_max_id(items, "PP") == 10

    def test_case_insensitive(self):
        items = [{"id": "bl-003"}, {"id": "BL-001"}]
        assert domain_tools.find_max_id(items, "BL") == 3

    def test_invalid_ids_skipped(self):
        items = [{"id": "BL-abc"}, {"id": "BL-002"}, {"id": "BLAH"}]
        assert domain_tools.find_max_id(items, "BL") == 2


class TestNextId:
    def test_basic(self):
        assert domain_tools.next_id(0, "PP") == "PP-001"

    def test_zero_padding(self):
        assert domain_tools.next_id(9, "BL") == "BL-010"

    def test_large_number(self):
        assert domain_tools.next_id(999, "GG") == "GG-1000"


class TestSimilarityScore:
    def test_identical(self):
        assert domain_tools.similarity_score("hello", "hello") == 1.0

    def test_different(self):
        score = domain_tools.similarity_score("hello", "world")
        assert score < 0.5

    def test_case_insensitive(self):
        assert domain_tools.similarity_score("Hello World", "hello world") == 1.0

    def test_close_but_different(self):
        score = domain_tools.similarity_score("Redis Cache TTL", "Redis Cache Config")
        assert 0.5 < score < 1.0


class TestAllGgItems:
    def test_with_entries(self):
        gg = copy.deepcopy(SEED_GG)
        items = domain_tools.all_gg_items(gg)
        assert len(items) == 3
        # Each item should have _table annotation
        tables = {item["_table"] for item in items}
        assert "field_validations" in tables
        assert "business_invariants" in tables

    def test_empty(self):
        gg = copy.deepcopy(EMPTY_GG)
        assert domain_tools.all_gg_items(gg) == []


class TestFindMaxGgId:
    def test_across_tables(self):
        gg = copy.deepcopy(SEED_GG)
        assert domain_tools.find_max_gg_id(gg) == 3

    def test_empty(self):
        gg = copy.deepcopy(EMPTY_GG)
        assert domain_tools.find_max_gg_id(gg) == 0


class TestLoadDomainFile:
    def test_missing_file_returns_empty(self, tmp_path):
        result = domain_tools.load_domain_file(tmp_path / "nonexistent.json", EMPTY_PP)
        assert result == EMPTY_PP
        # Ensure it's a copy, not the same object
        assert result is not EMPTY_PP

    def test_existing_file(self, seeded_project):
        path = seeded_project / ".domain" / "patterns_practices.json"
        result = domain_tools.load_domain_file(path, EMPTY_PP)
        assert len(result["rules"]) == 3


class TestSaveDomainFile:
    def test_creates_dirs_and_sets_last_updated(self, tmp_path):
        path = tmp_path / "sub" / "dir" / "test.json"
        data = copy.deepcopy(EMPTY_PP)
        domain_tools.save_domain_file(path, data)
        assert path.exists()
        saved = json.loads(path.read_text())
        assert saved["last_updated"] != ""
        assert len(saved["last_updated"]) == 10  # YYYY-MM-DD


# ===================================================================
# P1: Export --ids tests
# ===================================================================


class TestExportIds:
    def test_export_ids_filters_to_specific_rules(self, seeded_project, capsys):
        ns = make_namespace(
            command="export",
            project_root=str(seeded_project),
            ids="PP-001,PP-003",
        )
        domain_tools.cmd_export(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "ok"
        assert out["pp_count"] == 2
        exported_ids = {r["id"] for r in out["rules_exported"]}
        assert exported_ids == {"PP-001", "PP-003"}

    def test_export_ids_filters_associated_gg(self, seeded_project, capsys):
        """GG-002 (stored_in=PP-001) should be included; GG for PP-002 excluded."""
        ns = make_namespace(
            command="export",
            project_root=str(seeded_project),
            ids="PP-001",
        )
        domain_tools.cmd_export(ns)
        out = json.loads(capsys.readouterr().out)
        # GG-002 stored_in PP-001 should be included
        gg_ids = {g["id"] for g in out["gg_included"]}
        assert "GG-002" in gg_ids
        # No GG entries for PP-002
        assert all(g["id"] != "GG-002" or g["table"] == "field_validations" for g in out["gg_included"])

    def test_export_ids_nonexistent_error(self, seeded_project, capsys):
        ns = make_namespace(
            command="export",
            project_root=str(seeded_project),
            ids="PP-999",
        )
        with pytest.raises(SystemExit, match="1"):
            domain_tools.cmd_export(ns)

    def test_export_ids_single_rule(self, seeded_project, capsys):
        ns = make_namespace(
            command="export",
            project_root=str(seeded_project),
            ids="PP-001",
        )
        domain_tools.cmd_export(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["pp_count"] == 1
        assert out["rules_exported"][0]["id"] == "PP-001"

    def test_export_without_ids_exports_all(self, seeded_project, capsys):
        ns = make_namespace(
            command="export",
            project_root=str(seeded_project),
        )
        domain_tools.cmd_export(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["pp_count"] == 3

    def test_export_file_created(self, seeded_project, capsys):
        ns = make_namespace(
            command="export",
            project_root=str(seeded_project),
        )
        domain_tools.cmd_export(ns)
        out = json.loads(capsys.readouterr().out)
        export_path = Path(out["export_file"])
        assert export_path.exists()
        export_data = json.loads(export_path.read_text())
        assert "export_metadata" in export_data
        assert "rules" in export_data
        assert "gg_cross_references" in export_data

    def test_export_strips_source_confidence(self, seeded_project, capsys):
        ns = make_namespace(
            command="export",
            project_root=str(seeded_project),
        )
        domain_tools.cmd_export(ns)
        out = json.loads(capsys.readouterr().out)
        export_path = Path(out["export_file"])
        export_data = json.loads(export_path.read_text())
        for rule in export_data["rules"]:
            assert "source" not in rule
            assert "confidence" not in rule

    def test_export_empty_pp_error(self, project_root, capsys):
        ns = make_namespace(
            command="export",
            project_root=str(project_root),
        )
        with pytest.raises(SystemExit, match="1"):
            domain_tools.cmd_export(ns)


# ===================================================================
# P1: Import --ids tests
# ===================================================================


def _create_export_file(seeded_project, ids=None):
    """Helper: run export and return the export file path."""
    import io
    from contextlib import redirect_stdout

    ns = make_namespace(
        command="export",
        project_root=str(seeded_project),
        ids=ids,
    )
    buf = io.StringIO()
    with redirect_stdout(buf):
        domain_tools.cmd_export(ns)
    out = json.loads(buf.getvalue())
    return out["export_file"]


class TestImportIds:
    def test_import_analyze_ids_filters_rules(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        # Import into a fresh project
        target = tmp_path / "target"
        target.mkdir()
        dd = target / ".domain"
        dd.mkdir(parents=True)
        (dd / "business_logic.json").write_text(json.dumps(copy.deepcopy(EMPTY_BL)))
        (dd / "patterns_practices.json").write_text(json.dumps(copy.deepcopy(EMPTY_PP)))
        (dd / "guidance_guardrails.json").write_text(json.dumps(copy.deepcopy(EMPTY_GG)))

        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            analyze=True,
            ids="PP-001",
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "ok"
        assert out["stats"]["total_imported"] == 1
        assert out["import_plan"][0]["original_id"] == "PP-001"

    def test_import_analyze_ids_filters_gg(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        target = tmp_path / "target"
        target.mkdir()
        dd = target / ".domain"
        dd.mkdir(parents=True)
        (dd / "business_logic.json").write_text(json.dumps(copy.deepcopy(EMPTY_BL)))
        (dd / "patterns_practices.json").write_text(json.dumps(copy.deepcopy(EMPTY_PP)))
        (dd / "guidance_guardrails.json").write_text(json.dumps(copy.deepcopy(EMPTY_GG)))

        # Export all, then import only PP-003 (no GG entries reference PP-003)
        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            analyze=True,
            ids="PP-003",
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["stats"]["gg_entries"] == 0

    def test_import_apply_ids_imports_only_selected(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        target = tmp_path / "target"
        target.mkdir()
        dd = target / ".domain"
        dd.mkdir(parents=True)
        (dd / "business_logic.json").write_text(json.dumps(copy.deepcopy(EMPTY_BL)))
        (dd / "patterns_practices.json").write_text(json.dumps(copy.deepcopy(EMPTY_PP)))
        (dd / "guidance_guardrails.json").write_text(json.dumps(copy.deepcopy(EMPTY_GG)))

        # Write decisions to a file
        decisions = {"conflict_resolutions": {}, "skip_rules": []}
        decisions_file = tmp_path / "decisions.json"
        decisions_file.write_text(json.dumps(decisions))

        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            apply=True,
            ids="PP-001",
            decisions_json=str(decisions_file),
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "ok"
        assert len(out["rules_added"]) == 1
        assert out["rules_added"][0]["name"] == "Redis Cache TTL"

        # Verify only 1 rule in target PP file
        pp = json.loads((dd / "patterns_practices.json").read_text())
        assert len(pp["rules"]) == 1

    def test_import_ids_nonexistent_error(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        target = tmp_path / "target"
        target.mkdir()
        dd = target / ".domain"
        dd.mkdir(parents=True)
        (dd / "patterns_practices.json").write_text(json.dumps(copy.deepcopy(EMPTY_PP)))
        (dd / "guidance_guardrails.json").write_text(json.dumps(copy.deepcopy(EMPTY_GG)))

        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            analyze=True,
            ids="PP-999",
        )
        with pytest.raises(SystemExit, match="1"):
            domain_tools.cmd_import(ns)

    def test_import_without_ids_imports_all(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        target = tmp_path / "target"
        target.mkdir()
        dd = target / ".domain"
        dd.mkdir(parents=True)
        (dd / "business_logic.json").write_text(json.dumps(copy.deepcopy(EMPTY_BL)))
        (dd / "patterns_practices.json").write_text(json.dumps(copy.deepcopy(EMPTY_PP)))
        (dd / "guidance_guardrails.json").write_text(json.dumps(copy.deepcopy(EMPTY_GG)))

        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            analyze=True,
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["stats"]["total_imported"] == 3


# ===================================================================
# P4: Import full subcommand
# ===================================================================


class TestImportFull:
    def _setup_target(self, tmp_path):
        target = tmp_path / "target"
        target.mkdir()
        dd = target / ".domain"
        dd.mkdir(parents=True)
        (dd / "business_logic.json").write_text(json.dumps(copy.deepcopy(EMPTY_BL)))
        (dd / "patterns_practices.json").write_text(json.dumps(copy.deepcopy(EMPTY_PP)))
        (dd / "guidance_guardrails.json").write_text(json.dumps(copy.deepcopy(EMPTY_GG)))
        return target

    def test_analyze_new_classification(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        target = self._setup_target(tmp_path)
        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            analyze=True,
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["stats"]["new"] == 3
        assert out["stats"]["duplicates"] == 0

    def test_analyze_duplicate_detection(self, seeded_project, capsys, tmp_path):
        """Import into a project that already has the same rules."""
        export_file = _create_export_file(seeded_project)
        # Use seeded_project itself as target (rules already exist)
        ns = make_namespace(
            command="import",
            project_root=str(seeded_project),
            input_file=export_file,
            analyze=True,
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["stats"]["duplicates"] == 3

    def test_apply_new_rules_get_sequential_ids(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        target = self._setup_target(tmp_path)
        decisions = {"conflict_resolutions": {}, "skip_rules": []}
        decisions_file = tmp_path / "decisions.json"
        decisions_file.write_text(json.dumps(decisions))

        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            apply=True,
            decisions_json=str(decisions_file),
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        ids = [r["id"] for r in out["rules_added"]]
        assert ids == ["PP-001", "PP-002", "PP-003"]

    def test_apply_skip_rules_honored(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        target = self._setup_target(tmp_path)
        decisions = {"conflict_resolutions": {}, "skip_rules": ["PP-002"]}
        decisions_file = tmp_path / "decisions.json"
        decisions_file.write_text(json.dumps(decisions))

        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            apply=True,
            decisions_json=str(decisions_file),
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        added_names = {r["name"] for r in out["rules_added"]}
        assert "API Rate Limiting" not in added_names
        assert len(out["rules_added"]) == 2

    def test_apply_gg_stored_in_remapped(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        target = self._setup_target(tmp_path)
        decisions = {"conflict_resolutions": {}, "skip_rules": []}
        decisions_file = tmp_path / "decisions.json"
        decisions_file.write_text(json.dumps(decisions))

        ns = make_namespace(
            command="import",
            project_root=str(target),
            input_file=export_file,
            apply=True,
            decisions_json=str(decisions_file),
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        # GG entries should reference the new PP IDs
        for gg_entry in out["gg_added"]:
            assert gg_entry["stored_in"].startswith("PP-")

    def test_missing_file_error(self, project_root, capsys):
        ns = make_namespace(
            command="import",
            project_root=str(project_root),
            input_file="/nonexistent/file.json",
            analyze=True,
        )
        with pytest.raises(SystemExit, match="1"):
            domain_tools.cmd_import(ns)

    def test_invalid_file_error(self, project_root, capsys, tmp_path):
        bad_file = tmp_path / "bad.json"
        bad_file.write_text(json.dumps({"not": "valid"}))
        ns = make_namespace(
            command="import",
            project_root=str(project_root),
            input_file=str(bad_file),
            analyze=True,
        )
        with pytest.raises(SystemExit, match="1"):
            domain_tools.cmd_import(ns)

    def test_apply_conflict_keep_existing(self, seeded_project, capsys, tmp_path):
        """Export, modify a rule's convention, then import back — keep_existing."""
        export_file = _create_export_file(seeded_project)
        # Modify the export file to create a conflict (same name, different content)
        export_data = json.loads(Path(export_file).read_text())
        export_data["rules"][0]["convention"] = "COMPLETELY DIFFERENT CONVENTION FOR TESTING"
        modified_export = tmp_path / "modified_export.json"
        modified_export.write_text(json.dumps(export_data))

        decisions = {"conflict_resolutions": {"PP-001": "keep_existing"}, "skip_rules": []}
        decisions_file = tmp_path / "decisions.json"
        decisions_file.write_text(json.dumps(decisions))

        ns = make_namespace(
            command="import",
            project_root=str(seeded_project),
            input_file=str(modified_export),
            apply=True,
            decisions_json=str(decisions_file),
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        # The existing rule should be kept, conflicting one skipped
        # PP-001 should map to existing PP-001
        assert out["pp_remap"].get("PP-001") == "PP-001"

    def test_apply_conflict_use_imported(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        export_data = json.loads(Path(export_file).read_text())
        export_data["rules"][0]["convention"] = "COMPLETELY DIFFERENT CONVENTION FOR TESTING"
        modified_export = tmp_path / "modified_export.json"
        modified_export.write_text(json.dumps(export_data))

        decisions = {"conflict_resolutions": {"PP-001": "use_imported"}, "skip_rules": []}
        decisions_file = tmp_path / "decisions.json"
        decisions_file.write_text(json.dumps(decisions))

        ns = make_namespace(
            command="import",
            project_root=str(seeded_project),
            input_file=str(modified_export),
            apply=True,
            decisions_json=str(decisions_file),
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        replaced = [r for r in out["rules_added"] if r.get("status") == "replaced"]
        assert len(replaced) >= 1

    def test_apply_conflict_keep_both(self, seeded_project, capsys, tmp_path):
        export_file = _create_export_file(seeded_project)
        export_data = json.loads(Path(export_file).read_text())
        export_data["rules"][0]["convention"] = "COMPLETELY DIFFERENT CONVENTION FOR TESTING"
        modified_export = tmp_path / "modified_export.json"
        modified_export.write_text(json.dumps(export_data))

        decisions = {"conflict_resolutions": {"PP-001": "keep_both"}, "skip_rules": []}
        decisions_file = tmp_path / "decisions.json"
        decisions_file.write_text(json.dumps(decisions))

        ns = make_namespace(
            command="import",
            project_root=str(seeded_project),
            input_file=str(modified_export),
            apply=True,
            decisions_json=str(decisions_file),
        )
        domain_tools.cmd_import(ns)
        out = json.loads(capsys.readouterr().out)
        kept_both = [r for r in out["rules_added"] if r.get("status") == "kept-both"]
        assert len(kept_both) >= 1


# ===================================================================
# P5: Query
# ===================================================================


class TestQuery:
    def test_query_all(self, seeded_project, capsys):
        ns = make_namespace(
            command="query",
            project_root=str(seeded_project),
            all=True,
        )
        domain_tools.cmd_query(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "ok"
        assert len(out["matches"]) == 5  # 2 BL + 3 PP
        assert len(out["matched_entities"]) == 1
        assert len(out["matched_gg"]) == 3

    def test_query_keywords(self, seeded_project, capsys):
        ns = make_namespace(
            command="query",
            project_root=str(seeded_project),
            keywords="redis,cache",
        )
        domain_tools.cmd_query(ns)
        out = json.loads(capsys.readouterr().out)
        assert any("Redis" in m.get("name", "") for m in out["matches"])

    def test_query_ids(self, seeded_project, capsys):
        ns = make_namespace(
            command="query",
            project_root=str(seeded_project),
            ids="BL-001,PP-002",
        )
        domain_tools.cmd_query(ns)
        out = json.loads(capsys.readouterr().out)
        match_ids = {m["id"] for m in out["matches"]}
        assert match_ids == {"BL-001", "PP-002"}

    def test_query_entity_filter(self, seeded_project, capsys):
        ns = make_namespace(
            command="query",
            project_root=str(seeded_project),
            entity="order",
        )
        domain_tools.cmd_query(ns)
        out = json.loads(capsys.readouterr().out)
        assert len(out["matches"]) >= 1
        assert len(out["matched_entities"]) == 1

    def test_query_category_filter(self, seeded_project, capsys):
        ns = make_namespace(
            command="query",
            project_root=str(seeded_project),
            category="caching",
        )
        domain_tools.cmd_query(ns)
        out = json.loads(capsys.readouterr().out)
        assert len(out["matches"]) == 1
        assert out["matches"][0]["id"] == "PP-001"

    def test_query_constraint_type_filter(self, seeded_project, capsys):
        ns = make_namespace(
            command="query",
            project_root=str(seeded_project),
            constraint_type="business_invariant",
        )
        domain_tools.cmd_query(ns)
        out = json.loads(capsys.readouterr().out)
        assert len(out["matches"]) >= 1

    def test_query_markdown_format(self, seeded_project, capsys):
        ns = make_namespace(
            command="query",
            project_root=str(seeded_project),
            all=True,
            format="markdown",
        )
        domain_tools.cmd_query(ns)
        text = capsys.readouterr().out
        assert "## Rules" in text
        assert "## Entities" in text

    def test_query_empty_domain_error(self, project_root, capsys):
        ns = make_namespace(
            command="query",
            project_root=str(project_root),
            all=True,
        )
        with pytest.raises(SystemExit, match="1"):
            domain_tools.cmd_query(ns)


# ===================================================================
# P6: Enhance
# ===================================================================


class TestEnhance:
    def test_bl_rule_assigned_correct_id(self, seeded_project, capsys, tmp_path):
        rules_file = tmp_path / "rules.json"
        rules_file.write_text(json.dumps({
            "rules": [{
                "classification": "BL",
                "name": "New BL Rule",
                "type": "constraint",
                "entities": ["Order"],
                "rule": "Must have valid ID",
                "source": "test",
            }]
        }))
        ns = make_namespace(
            command="enhance",
            project_root=str(seeded_project),
            rules_json=str(rules_file),
        )
        domain_tools.cmd_enhance(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "ok"
        assert out["rules_added"][0]["id"] == "BL-003"
        assert "business_logic.json" in out["files_modified"]

    def test_pp_rule_assigned_correct_id(self, seeded_project, capsys, tmp_path):
        rules_file = tmp_path / "rules.json"
        rules_file.write_text(json.dumps({
            "rules": [{
                "classification": "PP",
                "name": "New PP Rule",
                "category": "testing",
                "description": "Test pattern",
                "convention": "Always test",
            }]
        }))
        ns = make_namespace(
            command="enhance",
            project_root=str(seeded_project),
            rules_json=str(rules_file),
        )
        domain_tools.cmd_enhance(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["rules_added"][0]["id"] == "PP-004"
        assert "patterns_practices.json" in out["files_modified"]

    def test_gg_entries_created(self, seeded_project, capsys, tmp_path):
        rules_file = tmp_path / "rules.json"
        rules_file.write_text(json.dumps({
            "rules": [{
                "classification": "BL",
                "name": "Rule With GG",
                "type": "constraint",
                "entities": ["Order"],
                "rule": "Max 100 items",
                "gg_entries": [{
                    "table": "field_validations",
                    "columns": {
                        "entity": "Order",
                        "field": "items_count",
                        "constraint": "max",
                        "value": "100",
                    }
                }]
            }]
        }))
        ns = make_namespace(
            command="enhance",
            project_root=str(seeded_project),
            rules_json=str(rules_file),
        )
        domain_tools.cmd_enhance(ns)
        out = json.loads(capsys.readouterr().out)
        assert len(out["gg_added"]) == 1
        assert out["gg_added"][0]["id"] == "GG-004"
        assert out["gg_added"][0]["stored_in"] == "BL-003"

    def test_sequential_ids_from_existing_max(self, project_root, capsys, tmp_path):
        """On empty project, first rule should be BL-001."""
        rules_file = tmp_path / "rules.json"
        rules_file.write_text(json.dumps({
            "rules": [{
                "classification": "BL",
                "name": "First Rule",
                "type": "constraint",
                "entities": [],
                "rule": "test",
            }]
        }))
        ns = make_namespace(
            command="enhance",
            project_root=str(project_root),
            rules_json=str(rules_file),
        )
        domain_tools.cmd_enhance(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["rules_added"][0]["id"] == "BL-001"

    def test_no_rules_error(self, project_root, capsys, tmp_path):
        rules_file = tmp_path / "rules.json"
        rules_file.write_text(json.dumps({"rules": []}))
        ns = make_namespace(
            command="enhance",
            project_root=str(project_root),
            rules_json=str(rules_file),
        )
        with pytest.raises(SystemExit, match="1"):
            domain_tools.cmd_enhance(ns)


# ===================================================================
# P7: Prune
# ===================================================================


class TestPrune:
    def test_analyze_finds_targets(self, seeded_project, capsys):
        ns = make_namespace(
            command="prune",
            project_root=str(seeded_project),
            ids="BL-001",
            analyze=True,
        )
        domain_tools.cmd_prune(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "ok"
        assert len(out["rules_to_remove"]) == 1
        assert out["rules_to_remove"][0]["id"] == "BL-001"

    def test_analyze_cascading_gg(self, seeded_project, capsys):
        ns = make_namespace(
            command="prune",
            project_root=str(seeded_project),
            ids="BL-001",
            analyze=True,
        )
        domain_tools.cmd_prune(ns)
        out = json.loads(capsys.readouterr().out)
        # GG-001 and GG-003 are stored_in BL-001
        cascading_ids = {g["id"] for g in out["cascading_gg"]}
        assert "GG-001" in cascading_ids
        assert "GG-003" in cascading_ids

    def test_analyze_not_found(self, seeded_project, capsys):
        ns = make_namespace(
            command="prune",
            project_root=str(seeded_project),
            ids="BL-999",
            analyze=True,
        )
        domain_tools.cmd_prune(ns)
        out = json.loads(capsys.readouterr().out)
        assert "BL-999" in out["not_found"]

    def test_analyze_related_rules(self, seeded_project, capsys):
        """BL-002 references Invoice, not Order, so should not be related."""
        ns = make_namespace(
            command="prune",
            project_root=str(seeded_project),
            ids="BL-002",
            analyze=True,
        )
        domain_tools.cmd_prune(ns)
        out = json.loads(capsys.readouterr().out)
        # BL-001 references Order. BL-002 references Invoice.
        # No related rules expected since no other rule shares Invoice entity.
        related_ids = {r["id"] for r in out["related_rules"]}
        assert "BL-001" not in related_ids

    def test_apply_removes_rules(self, seeded_project, capsys):
        ns = make_namespace(
            command="prune",
            project_root=str(seeded_project),
            ids="PP-002",
            apply=True,
        )
        domain_tools.cmd_prune(ns)
        out = json.loads(capsys.readouterr().out)
        assert "PP-002" in out["removed_rules"]
        # Verify file
        pp = json.loads((seeded_project / ".domain" / "patterns_practices.json").read_text())
        assert all(r["id"] != "PP-002" for r in pp["rules"])

    def test_apply_cascading_gg_cleanup(self, seeded_project, capsys):
        ns = make_namespace(
            command="prune",
            project_root=str(seeded_project),
            ids="BL-001",
            apply=True,
        )
        domain_tools.cmd_prune(ns)
        out = json.loads(capsys.readouterr().out)
        removed_gg_ids = {g["id"] for g in out["removed_gg"]}
        assert "GG-001" in removed_gg_ids
        assert "GG-003" in removed_gg_ids
        assert "guidance_guardrails.json" in out["files_modified"]

    def test_empty_domain_error(self, project_root, capsys):
        ns = make_namespace(
            command="prune",
            project_root=str(project_root),
            ids="BL-001",
            analyze=True,
        )
        with pytest.raises(SystemExit, match="1"):
            domain_tools.cmd_prune(ns)


# ===================================================================
# P8: Discover
# ===================================================================


class TestDiscover:
    def test_read_state_returns_stats(self, seeded_project, capsys):
        ns = make_namespace(
            command="discover",
            project_root=str(seeded_project),
            read_state=True,
        )
        domain_tools.cmd_discover(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "ok"
        assert out["max_ids"]["BL"] == 2
        assert out["max_ids"]["PP"] == 3
        assert out["max_ids"]["GG"] == 3
        assert out["stats"]["bl_rules"] == 2
        assert out["stats"]["pp_rules"] == 3

    def test_write_fresh_mode(self, project_root, capsys, tmp_path):
        input_data = {
            "entities": [{"name": "User", "source": "models/user.py", "type": "domain_entity"}],
            "rules": [
                {
                    "classification": "BL",
                    "name": "User must have email",
                    "type": "constraint",
                    "entities": ["User"],
                    "rule": "Email is required",
                    "source": "models/user.py",
                    "temp_id": "temp-bl-1",
                }
            ],
            "gg_entries": [
                {
                    "table": "field_validations",
                    "stored_in": "temp-bl-1",
                    "columns": {
                        "entity": "User",
                        "field": "email",
                        "constraint": "required",
                        "value": "true",
                    },
                }
            ],
        }
        input_file = tmp_path / "discover_input.json"
        input_file.write_text(json.dumps(input_data))

        ns = make_namespace(
            command="discover",
            project_root=str(project_root),
            write=True,
            input_json=str(input_file),
            mode="fresh",
        )
        domain_tools.cmd_discover(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["status"] == "ok"
        assert out["rules_added"][0]["id"] == "BL-001"
        # temp_id should be resolved in GG
        assert out["gg_added"][0]["stored_in"] == "BL-001"

    def test_write_creates_report(self, project_root, capsys, tmp_path):
        input_file = tmp_path / "input.json"
        input_file.write_text(json.dumps({"entities": [], "rules": [], "gg_entries": []}))
        ns = make_namespace(
            command="discover",
            project_root=str(project_root),
            write=True,
            input_json=str(input_file),
            mode="fresh",
        )
        domain_tools.cmd_discover(ns)
        out = json.loads(capsys.readouterr().out)
        assert "report_file" in out
        assert Path(out["report_file"]).exists()

    def test_write_incremental_mode(self, seeded_project, capsys, tmp_path):
        input_data = {
            "entities": [],
            "rules": [
                {
                    "classification": "PP",
                    "name": "New Pattern",
                    "category": "logging",
                    "description": "Structured logging",
                    "convention": "Use structured JSON logs",
                }
            ],
            "gg_entries": [],
        }
        input_file = tmp_path / "input.json"
        input_file.write_text(json.dumps(input_data))

        ns = make_namespace(
            command="discover",
            project_root=str(seeded_project),
            write=True,
            input_json=str(input_file),
            mode="incremental",
        )
        domain_tools.cmd_discover(ns)
        out = json.loads(capsys.readouterr().out)
        # Should be PP-004 since 3 already exist
        assert out["rules_added"][0]["id"] == "PP-004"
        # Existing rules should still be there
        assert out["stats"]["pp_rules"] == 4

    def test_read_state_empty_project(self, project_root, capsys):
        ns = make_namespace(
            command="discover",
            project_root=str(project_root),
            read_state=True,
        )
        domain_tools.cmd_discover(ns)
        out = json.loads(capsys.readouterr().out)
        assert out["max_ids"]["BL"] == 0
        assert out["stats"]["bl_rules"] == 0


# ===================================================================
# P9: CLI Integration Tests (subprocess)
# ===================================================================


class TestCLIIntegration:
    def test_export_exit_code_0(self, seeded_project):
        result = subprocess.run(
            ["uv", "run", TOOL_PATH, "export", "--project-root", str(seeded_project)],
            capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 0
        out = json.loads(result.stdout)
        assert out["status"] == "ok"

    def test_export_ids_via_cli(self, seeded_project):
        result = subprocess.run(
            ["uv", "run", TOOL_PATH, "export", "--project-root", str(seeded_project), "--ids", "PP-001,PP-003"],
            capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 0
        out = json.loads(result.stdout)
        assert out["pp_count"] == 2

    def test_export_error_exit_code_1(self, project_root):
        result = subprocess.run(
            ["uv", "run", TOOL_PATH, "export", "--project-root", str(project_root)],
            capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 1

    def test_import_analyze_ids_via_cli(self, seeded_project, tmp_path):
        # First export
        result = subprocess.run(
            ["uv", "run", TOOL_PATH, "export", "--project-root", str(seeded_project)],
            capture_output=True, text=True, timeout=30,
        )
        export_out = json.loads(result.stdout)
        export_file = export_out["export_file"]

        # Set up target
        target = tmp_path / "target"
        target.mkdir()
        dd = target / ".domain"
        dd.mkdir(parents=True)
        (dd / "business_logic.json").write_text(json.dumps(EMPTY_BL))
        (dd / "patterns_practices.json").write_text(json.dumps(EMPTY_PP))
        (dd / "guidance_guardrails.json").write_text(json.dumps(EMPTY_GG))

        result = subprocess.run(
            ["uv", "run", TOOL_PATH, "import", "--project-root", str(target),
             "--input-file", export_file, "--analyze", "--ids", "PP-001"],
            capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 0
        out = json.loads(result.stdout)
        assert out["stats"]["total_imported"] == 1

    def test_query_all_via_cli(self, seeded_project):
        result = subprocess.run(
            ["uv", "run", TOOL_PATH, "query", "--project-root", str(seeded_project), "--all"],
            capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 0
        out = json.loads(result.stdout)
        assert out["status"] == "ok"

    def test_enhance_from_stdin_via_cli(self, seeded_project):
        input_data = json.dumps({
            "rules": [{
                "classification": "PP",
                "name": "CLI Stdin Test",
                "category": "testing",
                "description": "Added via stdin",
                "convention": "test convention",
            }]
        })
        result = subprocess.run(
            ["uv", "run", TOOL_PATH, "enhance", "--project-root", str(seeded_project)],
            input=input_data,
            capture_output=True, text=True, timeout=30,
        )
        assert result.returncode == 0
        out = json.loads(result.stdout)
        assert out["rules_added"][0]["id"] == "PP-004"
