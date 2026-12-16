"""Drift protection between the canonical JSON Schema and the pydantic mirror.

Structural: identical op set, per-op property sets, required sets, and
additionalProperties=false on every object.
Behavioral: the shared corpus produces identical verdicts under jsonschema,
pydantic and the committed expected.json (the Rust engine runs the same corpus
in crates/ascend-contracts/tests/parity.rs).
"""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from ascend_brain.contracts import ACTION_ADAPTER, OP_NAMES, parse_action

ROOT = Path(__file__).resolve().parents[2]
CANONICAL = json.loads((ROOT / "schemas" / "action.v1.schema.json").read_text(encoding="utf-8"))
PYDANTIC = ACTION_ADAPTER.json_schema()


def _defs_by_const(schema: dict, key: str) -> dict:
    """Map const-value -> definition for discriminated unions (op or by)."""
    out = {}
    for definition in schema.get("$defs", {}).values():
        const = definition.get("properties", {}).get(key, {}).get("const")
        if const is not None:
            out[const] = definition
    return out


def test_op_sets_identical():
    canon_ops = set(_defs_by_const(CANONICAL, "op"))
    pyd_ops = set(_defs_by_const(PYDANTIC, "op"))
    assert canon_ops == pyd_ops == set(OP_NAMES)


def test_per_op_properties_required_and_strictness():
    canon = _defs_by_const(CANONICAL, "op")
    pyd = _defs_by_const(PYDANTIC, "op")
    for op in OP_NAMES:
        c, p = canon[op], pyd[op]
        assert set(c["properties"]) == set(p["properties"]), f"{op}: property drift"
        assert set(c["required"]) == set(p["required"]), f"{op}: required drift"
        assert c["additionalProperties"] is False, f"{op}: canonical not strict"
        assert p["additionalProperties"] is False, f"{op}: pydantic not strict"


def test_target_and_geometry_defs_match():
    for key, names in (("by", ("ref", "selector", "pixel")),):
        canon = _defs_by_const(CANONICAL, key)
        pyd = _defs_by_const(PYDANTIC, key)
        assert set(canon) == set(pyd) == set(names)
        for name in names:
            c, p = canon[name], pyd[name]
            assert set(c["properties"]) == set(p["properties"]), f"{name}: property drift"
            assert set(c["required"]) == set(p["required"]), f"{name}: required drift"
            assert c["additionalProperties"] is False
            assert p["additionalProperties"] is False
    for geo in ("Point", "Rect"):
        c = CANONICAL["$defs"][geo]
        p = PYDANTIC["$defs"][geo]
        assert set(c["properties"]) == set(p["properties"])
        assert set(c["required"]) == set(p["required"])
        assert c["additionalProperties"] is False and p["additionalProperties"] is False


def test_behavioral_corpus_three_way():
    corpus = (ROOT / "tests" / "parity" / "corpus.jsonl").read_text(encoding="utf-8").splitlines()
    expected = json.loads((ROOT / "tests" / "parity" / "expected.json").read_text(encoding="utf-8"))
    assert len(corpus) == len(expected)
    validator = Draft202012Validator(CANONICAL)
    for i, (line, exp) in enumerate(zip(corpus, expected)):
        doc = json.loads(line)
        schema_verdict = "accept" if validator.is_valid(doc) else "reject"
        try:
            parse_action(line)
            pyd_verdict = "accept"
        except Exception:
            pyd_verdict = "reject"
        assert schema_verdict == exp["verdict"], (
            f"line {i + 1} ({exp['note']}): jsonschema={schema_verdict} expected={exp['verdict']}"
        )
        assert pyd_verdict == exp["verdict"], (
            f"line {i + 1} ({exp['note']}): pydantic={pyd_verdict} expected={exp['verdict']}"
        )
