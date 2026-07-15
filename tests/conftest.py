"""Shared fixtures and helpers for domain_tools tests."""

import argparse
import copy
import json
import sys
from pathlib import Path

import pytest

# Make domain_tools importable (bundled under the plugin's scripts/ dir)
_SCRIPTS_DIR = Path(__file__).parent.parent / "plugins" / "domain-discipline" / "scripts"
sys.path.insert(0, str(_SCRIPTS_DIR))

import domain_tools  # noqa: E402

TOOL_PATH = str(_SCRIPTS_DIR / "domain_tools.py")

# ---------------------------------------------------------------------------
# Empty schemas (mirrors domain_tools constants)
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
# Seed data
# ---------------------------------------------------------------------------

SEED_BL = {
    "last_updated": "2025-01-01",
    "entities": [
        {
            "name": "Order",
            "source": "models/order.py",
            "type": "domain_entity",
            "fields": [
                {"field": "status", "type": "str", "constraints": "enum", "notes": "pending|approved|rejected"}
            ],
        }
    ],
    "technology_stack": [],
    "rules": [
        {
            "id": "BL-001",
            "name": "Order Cancellation",
            "type": "state_transition",
            "entities": ["Order"],
            "rule": "Order cannot be cancelled after shipping",
            "source": "models/order.py",
            "confidence": "high",
            "constraint_type": "business_invariant",
        },
        {
            "id": "BL-002",
            "name": "Invoice Calculation",
            "type": "calculation",
            "entities": ["Invoice"],
            "rule": "totalPrice = basePrice * quantity",
            "source": "models/invoice.py",
            "confidence": "high",
            "constraint_type": None,
        },
    ],
}

SEED_PP = {
    "last_updated": "2025-01-01",
    "technology_stack": [],
    "rules": [
        {
            "id": "PP-001",
            "name": "Redis Cache TTL",
            "category": "caching",
            "description": "Default TTL for Redis cache entries",
            "convention": "Set TTL to 300s for cached API responses",
            "source": "config/redis.py",
            "confidence": "high",
            "constraint_type": None,
        },
        {
            "id": "PP-002",
            "name": "API Rate Limiting",
            "category": "api",
            "description": "Rate limiting for public API endpoints",
            "convention": "100 requests per minute per API key",
            "source": "middleware/rate_limit.py",
            "confidence": "high",
            "constraint_type": None,
        },
        {
            "id": "PP-003",
            "name": "CORS Config",
            "category": "security",
            "description": "Cross-origin resource sharing configuration",
            "convention": "Allow only whitelisted origins in production",
            "source": "config/cors.py",
            "confidence": "high",
            "constraint_type": None,
        },
    ],
}

SEED_GG = {
    "last_updated": "2025-01-01",
    "field_validations": [
        {
            "id": "GG-001",
            "entity": "Order",
            "field": "quantity",
            "constraint": "min",
            "value": "1",
            "stored_in": "BL-001",
        },
        {
            "id": "GG-002",
            "entity": "CacheEntry",
            "field": "ttl",
            "constraint": "range",
            "value": "60-3600",
            "stored_in": "PP-001",
        },
    ],
    "business_invariants": [
        {
            "id": "GG-003",
            "invariant": "Order total must be positive",
            "entities": ["Order"],
            "stored_in": "BL-001",
        },
    ],
    "immutability_rules": [],
    "access_control_rules": [],
    "encapsulation_rules": [],
}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def project_root(tmp_path):
    """Create an isolated temp dir with empty domain JSON files."""
    dd = tmp_path / ".domain"
    dd.mkdir(parents=True)
    (dd / "business_logic.json").write_text(json.dumps(copy.deepcopy(EMPTY_BL), indent=2))
    (dd / "patterns_practices.json").write_text(json.dumps(copy.deepcopy(EMPTY_PP), indent=2))
    (dd / "guidance_guardrails.json").write_text(json.dumps(copy.deepcopy(EMPTY_GG), indent=2))
    return tmp_path


@pytest.fixture
def seeded_project(project_root):
    """Populate domain files with known test data."""
    dd = project_root / ".domain"
    (dd / "business_logic.json").write_text(json.dumps(copy.deepcopy(SEED_BL), indent=2))
    (dd / "patterns_practices.json").write_text(json.dumps(copy.deepcopy(SEED_PP), indent=2))
    (dd / "guidance_guardrails.json").write_text(json.dumps(copy.deepcopy(SEED_GG), indent=2))
    return project_root


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_namespace(**kwargs):
    """Build argparse.Namespace with sensible defaults for cmd_* functions."""
    defaults = {
        "project_root": None,
        "ids": None,
        "all": False,
        "keywords": None,
        "entity": None,
        "constraint_type": None,
        "category": None,
        "format": "json",
        "rules_json": None,
        "analyze": False,
        "apply": False,
        "input_file": None,
        "decisions_json": None,
        "read_state": False,
        "write": False,
        "input_json": None,
        "mode": None,
        "command": None,
    }
    defaults.update(kwargs)
    return argparse.Namespace(**defaults)
