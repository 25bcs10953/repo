"""Both canonical schemas must themselves be valid JSON Schema 2020-12."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]


def test_action_schema_is_valid_2020_12():
    schema = json.loads((ROOT / "schemas" / "action.v1.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)


def test_skill_schema_is_valid_2020_12():
    schema = json.loads((ROOT / "schemas" / "skill.v1.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
