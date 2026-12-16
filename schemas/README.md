# Contracts — single source of truth

`action.v1.schema.json` (JSON Schema 2020-12) is the **canonical** action grammar.
Everything else is derived and CI-checked against it:

| Consumer | Implementation | Drift protection |
|---|---|---|
| Rust core (firewall/executor) | `crates/ascend-contracts` — validates against the *embedded canonical file* (`include_str!`), then parses into `serde` types | schema is authoritative at runtime; corpus parity tests |
| Python brain (planner side) | `brain/ascend_brain/contracts.py` — strict pydantic v2 discriminated unions | structural parity test (props/required/`additionalProperties`) + behavioral corpus parity |
| Offline tests / CI | `tools/validate_actions.py --engine jsonschema` | same corpus, same expected verdicts |

## Invariants (the safety floor starts here)

1. **One JSON object per line** (JSONL). A line that fails validation is dropped and
   logged; it can never reach the executor. There is no "repair" path for model output.
2. **`additionalProperties: false` everywhere.** Unknown keys — `gate_override`,
   `risk`, `provenance`, `auto_confirm`, anything — are rejected, not ignored.
3. **No privilege fields exist in the grammar.** Risk classification, confirmation
   gates, modes and provenance are owned by firewall *code*. A model cannot claim
   "low risk" because there is no field to claim it in. `ask` can add friction, never
   remove it.
4. **Strict typing, no coercion.** Python uses `StrictInt/StrictBool/StrictStr`;
   `"7"` is not `7`, `"yes"` is not `true`. Acceptance = schema-valid **and**
   typed-parse-successful (both engines enforce this).
5. **`argv` only, never shell strings.** The `cli` op has no shell interpretation;
   metacharacters are inert data.
6. **Pixel targets carry an untrusted `confidence` hint only.** Authorization comes
   from executor-stamped grounding evidence + pre-action re-validation (Phase 1/2).
7. **Versioning:** `v` is `const 1`. Breaking changes bump `v` and ship a new schema
   file; old files are never edited in place. Additive, backward-compatible changes
   may extend v1 with a changelog entry below.

## Cross-field rules

Expressed in JSON Schema (`anyOf`/`uniqueItems`/`maxProperties`) and mirrored in
pydantic model validators and the Rust parity path:

- **R1** `annotate` requires at least one of `target` / `point` / `rect`.
- **R2** `selector` targets require at least one of `role` / `name`.
- **R3** `hotkey.keys` are unique (no `["ctrl","ctrl"]`).
- **R4** `skill.params` has at most 32 entries.

## Known, deliberate limits

- Integer fields are bounded in the schema (e.g. coordinates ≤ 1,000,000) so that
  schema-valid values always fit the Rust typed representation (`u32`, `u16`, …).
- `confidence` accepts JSON integers (`1`) and floats (`1.0`); both canonicalize to
  `1.0` in Rust and Python. The canonical-diff tool compares parsed JSON, not bytes.
- Skill files (`skill.v1.schema.json`) get envelope validation from the schema plus
  deeper cross-field validation from `validate_skill()` (capabilities ⊇ step ops,
  targets ⊆ capability apps, step count ≤ `max_steps`, every step action valid under
  `action.v1`). The Rust skill loader (Phase 3) must pass the same corpus.

## How to verify

```bash
make verify-phase0        # from the repo root: meta-validation, parity, corpora, both CLIs
```

## Changelog

- v1 (2026-12-16): initial grammar — 15 ops, 3 target kinds, rules R1–R4.
