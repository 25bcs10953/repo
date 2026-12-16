#!/usr/bin/env python3
"""Validate JSONL action lines against the canonical contract (Python engines).

Usage:
  validate_actions.py <file.jsonl | -> [--engine pydantic|jsonschema]
                      [--expected <expected.json>] [--canonical]

Output format is identical to the Rust `ascend-validate` binary so engines are
diffable. Exit codes: 0 = ran (and parity OK if --expected); 1 = mismatch/IO.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))

from ascend_brain.contracts import ACTION_ADAPTER, canonical_json, parse_action  # noqa: E402

_SCHEMA_VALIDATOR = None


def _schema_validator():
    global _SCHEMA_VALIDATOR
    if _SCHEMA_VALIDATOR is None:
        from jsonschema import Draft202012Validator

        schema = json.loads(
            (ROOT / "schemas" / "action.v1.schema.json").read_text(encoding="utf-8")
        )
        Draft202012Validator.check_schema(schema)
        _SCHEMA_VALIDATOR = Draft202012Validator(schema)
    return _SCHEMA_VALIDATOR


def sanitize(msg: str) -> str:
    return " ".join(msg.split())[:160]


def verdict_pydantic(line: str):
    try:
        action = parse_action(line)
        return "accept", action.op, canonical_json(action), ""
    except Exception as exc:  # pydantic.ValidationError or JSON decode error
        return "reject", None, None, sanitize(str(exc))


def verdict_jsonschema(line: str):
    try:
        doc = json.loads(line)
    except Exception as exc:
        return "reject", None, None, sanitize(f"json: {exc}")
    errors = sorted(_schema_validator().iter_errors(doc), key=lambda e: str(e.path))
    if errors:
        return "reject", None, None, sanitize(f"schema: {errors[0].message}")
    op = doc.get("op") if isinstance(doc, dict) else None
    return "accept", op, None, ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", help="JSONL file, or - for stdin")
    ap.add_argument("--engine", choices=["pydantic", "jsonschema"], default="pydantic")
    ap.add_argument("--expected", help="expected verdicts JSON (line-aligned)")
    ap.add_argument("--canonical", action="store_true", help="emit canonical JSON for accepted lines")
    args = ap.parse_args()

    if args.canonical and args.engine != "pydantic":
        print("error: --canonical requires --engine pydantic", file=sys.stderr)
        return 1

    engine = verdict_pydantic if args.engine == "pydantic" else verdict_jsonschema

    try:
        if args.file == "-":
            lines = sys.stdin.read().splitlines()
        else:
            lines = Path(args.file).read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    expected = None
    if args.expected:
        try:
            expected = json.loads(Path(args.expected).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"error: cannot load expected verdicts: {exc}", file=sys.stderr)
            return 1

    total = accepted = rejected = 0
    verdicts: list[str] = []
    for line in lines:
        total += 1
        verdict, op, canonical, msg = engine(line)
        verdicts.append(verdict)
        if verdict == "accept":
            accepted += 1
            if args.canonical:
                print(canonical)
            else:
                print(f"line {total}: ok op={op}")
        else:
            rejected += 1
            if not args.canonical:
                print(f"line {total}: reject code=validate msg={msg}")

    summary = f"summary total={total} accepted={accepted} rejected={rejected}"
    print(summary, file=sys.stderr if args.canonical else sys.stdout)

    if expected is not None:
        if len(expected) != total:
            print(f"parity: MISMATCH expected {len(expected)} verdicts, got {total} lines", file=sys.stderr)
            return 1
        mismatches = 0
        for exp, got in zip(expected, verdicts):
            if exp["verdict"] != got:
                mismatches += 1
                print(
                    f"parity: MISMATCH line {exp['line']} expected {exp['verdict']} got {got}",
                    file=sys.stderr,
                )
        if mismatches:
            print(f"parity: FAILED {mismatches}/{total}")
            return 1
        print(f"parity: OK {total}/{total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
