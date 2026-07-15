"""Validates the plugin + marketplace manifests parse and carry required fields."""

import json
from pathlib import Path

REPO = Path(__file__).parent.parent


def test_marketplace_manifest_valid():
    m = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
    assert m["name"] == "kaleho"
    assert m["owner"]["name"], "owner.name is required"
    entry = next(p for p in m["plugins"] if p["name"] == "domain-discipline")
    assert entry["source"] == "./plugins/domain-discipline"
    assert entry.get("description")


def test_plugin_manifest_valid():
    p = json.loads(
        (REPO / "plugins" / "domain-discipline" / ".claude-plugin" / "plugin.json").read_text()
    )
    assert p["name"] == "domain-discipline"
    assert p["version"], "version is required"
    assert p["description"], "description is required"


def test_plugin_source_dir_exists():
    """The marketplace source path must resolve to a real plugin dir with a manifest."""
    src = REPO / "plugins" / "domain-discipline" / ".claude-plugin" / "plugin.json"
    assert src.is_file()
