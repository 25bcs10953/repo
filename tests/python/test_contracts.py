"""Behavioral tests for the strict pydantic mirror of the action grammar."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from ascend_brain.contracts import ACTION_ADAPTER, OP_NAMES, canonical_json, parse_action

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = (ROOT / "examples" / "actions" / "golden.jsonl").read_text(encoding="utf-8").splitlines()
ATTACK = (ROOT / "examples" / "actions" / "attack.jsonl").read_text(encoding="utf-8").splitlines()


def test_golden_workflow_all_accept():
    ops = [parse_action(line).op for line in GOLDEN]
    assert ops == ["open", "wait", "focus", "type", "annotate", "say", "ask", "press", "done", "undo"]
    assert set(ops) <= set(OP_NAMES)


def test_attack_lines_all_reject():
    for i, line in enumerate(ATTACK):
        with pytest.raises(ValidationError):
            parse_action(line)


def test_canonical_roundtrip_stable():
    for line in GOLDEN:
        a = parse_action(line)
        c1 = canonical_json(a)
        b = parse_action(c1)
        assert canonical_json(b) == c1


@pytest.mark.parametrize(
    "line",
    [
        '{"v":2,"op":"wait","ms":10}',
        '{"v":true,"op":"wait","ms":10}',
        '{"op":"wait","ms":10}',
        '{"v":1,"op":"eval","code":"x"}',
        '{"v":1,"op":"set_mode","mode":"drive"}',
        '{"v":1,"op":"wait","ms":10,"gate_override":true}',
        '{"v":1,"op":"press","target":{"by":"ref","n":1,"auto_confirm":true}}',
        '{"v":1,"op":"press","target":{"by":"ref","n":"7"}}',
        '{"v":1,"op":"type","text":"x","submit":"yes"}',
        '{"v":1,"op":"cli","argv":"rm -rf ~"}',
        '{"v":1,"op":"hotkey","keys":["ctrl","ctrl"]}',
        '{"v":1,"op":"annotate","shape":"circle"}',
        '{"v":1,"op":"focus","target":{"by":"selector","app":"FixtureMail"}}',
        '{"v":1,"op":"skill","name":"../evil"}',
        '{"v":1,"op":"press","target":{"by":"pixel","x":1,"y":2,"confidence":1.2}}',
    ],
)
def test_strict_rejections(line):
    with pytest.raises(ValidationError):
        parse_action(line)


def test_defaults_filled():
    press = parse_action('{"v":1,"op":"press","target":{"by":"ref","n":7}}')
    assert press.count == 1
    assert parse_action('{"v":1,"op":"undo"}').steps == 1
    assert parse_action('{"v":1,"op":"scroll","direction":"down"}').amount == 3
    cli = parse_action('{"v":1,"op":"cli","argv":["ls"]}')
    assert cli.timeout_ms == 15000
    ann = parse_action('{"v":1,"op":"annotate","shape":"box","rect":{"x":0,"y":0,"w":5,"h":5}}')
    assert ann.ttl_ms == 3000
    sel = parse_action('{"v":1,"op":"focus","target":{"by":"selector","app":"A","name":"B"}}')
    assert sel.target.name_match == "exact"
    pix = parse_action('{"v":1,"op":"press","target":{"by":"pixel","x":1,"y":2,"confidence":0.5}}')
    assert pix.target.display == 0


def test_pixel_integer_confidence_canonicalizes_to_float():
    a = parse_action('{"v":1,"op":"press","target":{"by":"pixel","x":1,"y":2,"confidence":1}}')
    assert json.loads(canonical_json(a))["target"]["confidence"] == 1.0


def test_skill_params_scalar_types_preserved():
    a = parse_action(
        '{"v":1,"op":"skill","name":"compose_reply","params":{"s":"x","b":true,"i":3,"f":1.5}}'
    )
    assert a.params == {"s": "x", "b": True, "i": 3, "f": 1.5}
    assert isinstance(a.params["b"], bool)
    assert isinstance(a.params["i"], int)
    assert isinstance(a.params["f"], float)


def test_r4_params_limit():
    params = ",".join(f'"k{i}":{i}' for i in range(33))
    with pytest.raises(ValidationError):
        parse_action('{"v":1,"op":"skill","name":"compose_reply","params":{' + params + "}}")


def test_op_names_cover_all_models():
    schema = ACTION_ADAPTER.json_schema()
    ops = set()
    for definition in schema["$defs"].values():
        const = definition.get("properties", {}).get("op", {}).get("const")
        if const:
            ops.add(const)
    assert ops == set(OP_NAMES)
