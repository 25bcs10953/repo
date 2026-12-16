"""Typed action contracts (pydantic v2, strict) — mirrors schemas/action.v1.schema.json.

Design rules (see schemas/README.md):
- extra="forbid" everywhere: unknown keys are rejected, never ignored.
- Strict types: no coercion ("7" is not 7, "yes" is not true).
- No risk/gate/provenance/override fields exist: the firewall owns those in code.
- Cross-field rules R1..R4 mirror the JSON Schema anyOf/uniqueItems/maxProperties.

Drift protection: tests/python/test_schema_parity.py compares this module's generated
JSON Schema (property sets, required sets, additionalProperties) against the canonical
file, and a behavioral corpus asserts identical accept/reject verdicts across
jsonschema, pydantic and the Rust serde+schema path.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    StringConstraints,
    TypeAdapter,
    field_validator,
    model_validator,
)

# ---------------------------------------------------------------------------
# Shared scalar types
# ---------------------------------------------------------------------------

ActionId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,40}$")]
Key = Annotated[
    str,
    StringConstraints(
        pattern=r"^(?:ctrl|alt|shift|meta|enter|tab|esc|space|backspace|delete|up|down|"
        r"left|right|home|end|pageup|pagedown|f(?:[1-9]|1[0-2])|[a-z0-9])$"
    ),
]
SkillName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
SemVer = Annotated[str, StringConstraints(pattern=r"^\d+\.\d+\.\d+$")]
ParamValue = Union[StrictStr, StrictBool, StrictInt, float]

Coord = Annotated[StrictInt, Field(ge=0, le=1_000_000)]


def _cfg() -> ConfigDict:
    return ConfigDict(extra="forbid", strict=True, validate_default=True)


class _Model(BaseModel):
    model_config = _cfg()


# ---------------------------------------------------------------------------
# Targets (discriminated on "by")
# ---------------------------------------------------------------------------


class RefTarget(_Model):
    by: Literal["ref"]
    n: Annotated[StrictInt, Field(ge=0, le=65535)]


class SelectorTarget(_Model):
    by: Literal["selector"]
    app: Annotated[StrictStr, StringConstraints(min_length=1, max_length=200)]
    role: Annotated[StrictStr, StringConstraints(min_length=1, max_length=80)] | None = None
    name: Annotated[StrictStr, StringConstraints(min_length=1, max_length=300)] | None = None
    name_match: Literal["exact", "contains"] = "exact"
    index: Annotated[StrictInt, Field(ge=0, le=10000)] | None = None

    @model_validator(mode="after")
    def _r2_role_or_name(self) -> "SelectorTarget":
        if self.role is None and self.name is None:
            raise ValueError("R2: selector target requires at least one of role/name")
        return self


class PixelTarget(_Model):
    by: Literal["pixel"]
    x: Coord
    y: Coord
    display: Annotated[StrictInt, Field(ge=0, le=63)] = 0
    # UNTRUSTED hint from the grounder lane; authorization is executor-stamped
    # grounding evidence + pre-action re-validation, never this number.
    confidence: Annotated[float, Field(ge=0.0, le=1.0)]


Target = Annotated[
    Union[RefTarget, SelectorTarget, PixelTarget],
    Field(discriminator="by"),
]


class Point(_Model):
    x: Coord
    y: Coord


class Rect(_Model):
    x: Coord
    y: Coord
    w: Annotated[StrictInt, Field(ge=1, le=20000)]
    h: Annotated[StrictInt, Field(ge=1, le=20000)]


# ---------------------------------------------------------------------------
# Actions (discriminated on "op") — envelope fields v/id live on the base model
# ---------------------------------------------------------------------------


class _ActionModel(_Model):
    """Envelope shared by every action. v must be the integer 1 — never true."""

    v: Literal[1]
    id: ActionId | None = None

    @field_validator("v", mode="before")
    @classmethod
    def _v_not_bool(cls, value):
        # bool is a subclass of int in Python; Literal[1] alone would accept
        # True. The contract says integer 1, so reject booleans explicitly.
        if isinstance(value, bool):
            raise ValueError("v must be the integer 1, not a boolean")
        return value


class PressAction(_ActionModel):
    op: Literal["press"]
    target: Target
    count: Annotated[StrictInt, Field(ge=1, le=3)] = 1


class TypeAction(_ActionModel):
    op: Literal["type"]
    text: Annotated[StrictStr, StringConstraints(min_length=1, max_length=4000)]
    target: Target | None = None
    clear_first: StrictBool = False
    submit: StrictBool = False


class FocusAction(_ActionModel):
    op: Literal["focus"]
    target: Target


class ScrollAction(_ActionModel):
    op: Literal["scroll"]
    direction: Literal["up", "down", "left", "right"]
    amount: Annotated[StrictInt, Field(ge=1, le=50)] = 3
    target: Target | None = None


class HotkeyAction(_ActionModel):
    op: Literal["hotkey"]
    keys: Annotated[list[Key], Field(min_length=1, max_length=4)]

    @model_validator(mode="after")
    def _r3_unique_keys(self) -> "HotkeyAction":
        if len(set(self.keys)) != len(self.keys):
            raise ValueError("R3: hotkey keys must be unique")
        return self


class OpenAction(_ActionModel):
    op: Literal["open"]
    app: Annotated[StrictStr, StringConstraints(min_length=1, max_length=200)]


class CliAction(_ActionModel):
    op: Literal["cli"]
    argv: Annotated[
        list[Annotated[StrictStr, StringConstraints(min_length=1, max_length=4096)]],
        Field(min_length=1, max_length=64),
    ]
    cwd: Annotated[StrictStr, StringConstraints(min_length=1, max_length=4096)] | None = None
    timeout_ms: Annotated[StrictInt, Field(ge=100, le=120000)] = 15000
    stdin: Annotated[StrictStr, StringConstraints(max_length=64000)] | None = None


class WaitAction(_ActionModel):
    op: Literal["wait"]
    ms: Annotated[StrictInt, Field(ge=1, le=30000)]


class SayAction(_ActionModel):
    op: Literal["say"]
    text: Annotated[StrictStr, StringConstraints(min_length=1, max_length=600)]


class AnnotateAction(_ActionModel):
    op: Literal["annotate"]
    shape: Literal["circle", "arrow", "box", "label"]
    target: Target | None = None
    point: Point | None = None
    rect: Rect | None = None
    label: Annotated[StrictStr, StringConstraints(max_length=120)] | None = None
    ttl_ms: Annotated[StrictInt, Field(ge=100, le=15000)] = 3000

    @model_validator(mode="after")
    def _r1_location(self) -> "AnnotateAction":
        if self.target is None and self.point is None and self.rect is None:
            raise ValueError("R1: annotate requires at least one of target/point/rect")
        return self


class AskAction(_ActionModel):
    op: Literal["ask"]
    question: Annotated[StrictStr, StringConstraints(min_length=1, max_length=300)]
    gate: Literal["send", "delete", "pay", "credentials", "destructive", "other"]


class SkillAction(_ActionModel):
    op: Literal["skill"]
    name: SkillName
    version: SemVer | None = None
    params: dict[str, ParamValue] | None = None

    @model_validator(mode="after")
    def _r4_param_count(self) -> "SkillAction":
        if self.params is not None and len(self.params) > 32:
            raise ValueError("R4: skill params has at most 32 entries")
        return self


class UndoAction(_ActionModel):
    op: Literal["undo"]
    steps: Annotated[StrictInt, Field(ge=1, le=20)] = 1


class DoneAction(_ActionModel):
    op: Literal["done"]
    summary: Annotated[StrictStr, StringConstraints(min_length=1, max_length=500)]


class FailAction(_ActionModel):
    op: Literal["fail"]
    reason: Annotated[StrictStr, StringConstraints(min_length=1, max_length=500)]
    retryable: StrictBool = False


Action = Annotated[
    Union[
        PressAction,
        TypeAction,
        FocusAction,
        ScrollAction,
        HotkeyAction,
        OpenAction,
        CliAction,
        WaitAction,
        SayAction,
        AnnotateAction,
        AskAction,
        SkillAction,
        UndoAction,
        DoneAction,
        FailAction,
    ],
    Field(discriminator="op"),
]

ACTION_ADAPTER: TypeAdapter = TypeAdapter(Action)

OP_NAMES: tuple[str, ...] = (
    "press", "type", "focus", "scroll", "hotkey", "open", "cli", "wait",
    "say", "annotate", "ask", "skill", "undo", "done", "fail",
)


def parse_action(line: str):
    """Parse one JSONL line into a typed Action. Raises pydantic.ValidationError.

    This is the ONLY sanctioned entry point from untrusted text to typed actions.
    """
    return ACTION_ADAPTER.validate_json(line)


def canonical_json(action) -> str:
    """Deterministic canonical form: defaults filled, None fields omitted."""
    return action.model_dump_json(exclude_none=True)
