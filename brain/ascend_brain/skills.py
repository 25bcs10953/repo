"""Skill manifest validation (format designed in Phase 0; compiler/replay land in Phase 3).

Two layers:
1. JSON Schema (schemas/skill.v1.schema.json) — envelope, types, bounds.
2. Cross-field semantics here — capabilities ceiling, per-step action validity.

A skill is DATA until the user explicitly installs it. validate_skill() is the
import gate; the Rust replay loader (Phase 3) must pass the same corpus.
"""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import ValidationError

from .contracts import ACTION_ADAPTER

_ROOT = Path(__file__).resolve().parents[2]
SKILL_SCHEMA_PATH = _ROOT / "schemas" / "skill.v1.schema.json"
ACTION_SCHEMA_PATH = _ROOT / "schemas" / "action.v1.schema.json"

_skill_validator: Draft202012Validator | None = None


def _validator() -> Draft202012Validator:
    global _skill_validator
    if _skill_validator is None:
        schema = json.loads(SKILL_SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        _skill_validator = Draft202012Validator(schema)
    return _skill_validator


class SkillError(ValueError):
    """Raised when a skill document is invalid or exceeds its capability manifest."""


def validate_skill(doc: dict) -> dict:
    """Validate a parsed skill document. Returns it unchanged on success.

    Raises SkillError with a single-line reason on any violation.
    """
    errors = sorted(_validator().iter_errors(doc), key=lambda e: str(e.path))
    if errors:
        e = errors[0]
        loc = "/".join(str(p) for p in e.path) or "<root>"
        raise SkillError(f"schema: {loc}: {e.message}")

    caps = doc["capabilities"]
    allowed_ops = set(caps["ops"])
    allowed_apps = set(caps["apps"])
    max_steps = caps.get("max_steps", 100)
    steps = doc["steps"]

    if len(steps) > max_steps:
        raise SkillError(f"capabilities: {len(steps)} steps exceed max_steps={max_steps}")

    for app in doc["targets"]:
        if app not in allowed_apps:
            raise SkillError(f"capabilities: target app {app!r} not in capabilities.apps")

    for i, step in enumerate(steps):
        action = step["action"]
        try:
            typed = ACTION_ADAPTER.validate_python(action)
        except ValidationError as exc:
            first = exc.errors()[0]
            loc = ".".join(str(p) for p in first["loc"]) or "<root>"
            raise SkillError(f"step {i}: action invalid at {loc}: {first['msg']}") from exc
        if typed.op not in allowed_ops:
            raise SkillError(f"capabilities: step {i} op {typed.op!r} not in capabilities.ops")
        target = getattr(typed, "target", None)
        if target is not None and getattr(target, "by", None) == "selector":
            if target.app not in allowed_apps:
                raise SkillError(
                    f"capabilities: step {i} targets app {target.app!r} not in capabilities.apps"
                )
    return doc


def load_skill(path: Path) -> dict:
    return validate_skill(json.loads(path.read_text(encoding="utf-8")))
