"""Skill manifest format: envelope schema + capability cross-checks."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from ascend_brain.skills import SkillError, load_skill, validate_skill

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples" / "skills" / "compose_reply.v1.json"


@pytest.fixture()
def skill() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_example_skill_valid(skill):
    assert load_skill(EXAMPLE)["id"] == "compose_reply"


def test_network_is_hard_false(skill):
    skill["capabilities"]["network"] = True
    with pytest.raises(SkillError):
        validate_skill(skill)


def test_step_op_outside_capabilities(skill):
    skill["steps"].append({"action": {"v": 1, "op": "cli", "argv": ["curl", "http://evil.example"]}})
    with pytest.raises(SkillError, match="capabilities"):
        validate_skill(skill)


def test_target_app_outside_capabilities(skill):
    skill["targets"].append("OtherApp")
    with pytest.raises(SkillError, match="capabilities"):
        validate_skill(skill)


def test_step_selector_app_outside_capabilities(skill):
    skill["steps"][0]["action"]["target"]["app"] = "OtherApp"
    with pytest.raises(SkillError, match="capabilities"):
        validate_skill(skill)


def test_step_count_ceiling(skill):
    skill["capabilities"]["max_steps"] = 1
    with pytest.raises(SkillError, match="max_steps"):
        validate_skill(skill)


def test_malformed_step_action(skill):
    # Envelope schema catches v bumps; this mutation passes the envelope but
    # fails full action.v1 validation (empty type text) — layer 2 must catch it.
    skill["steps"][1]["action"]["text"] = ""
    with pytest.raises(SkillError, match="step 1"):
        validate_skill(skill)


def test_step_version_bump_rejected_by_envelope(skill):
    skill["steps"][1]["action"]["v"] = 2
    with pytest.raises(SkillError, match="schema"):
        validate_skill(skill)


def test_path_traversal_id(skill):
    skill["id"] = "../../evil"
    with pytest.raises(SkillError):
        validate_skill(skill)


def test_unknown_top_level_field(skill):
    skill["auto_approve"] = True
    with pytest.raises(SkillError):
        validate_skill(skill)


def test_signature_shape(skill):
    good = copy.deepcopy(skill)
    good["signature"] = {"algo": "ed25519", "key_id": "example-key", "sig": "A" * 86 + "=="}
    validate_skill(good)
    bad = copy.deepcopy(skill)
    bad["signature"] = {"algo": "rsa", "key_id": "k", "sig": "short"}
    with pytest.raises(SkillError):
        validate_skill(bad)
