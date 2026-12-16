//! Typed action contracts for Ascend.
//!
//! The canonical JSON Schema (`schemas/action.v1.schema.json`) is embedded at
//! compile time and is authoritative at runtime: a line is accepted only if it
//! is schema-valid AND parses into the strict serde types below. There is no
//! coercion and no repair path — malformed model output can never reach the
//! executor.
//!
//! The grammar deliberately has NO risk/gate/provenance/override fields:
//! those are owned by firewall code (Phase 1), not by model output.
//!
//! Python mirror: `brain/ascend_brain/contracts.py` (strict pydantic v2).
//! Drift protection: structural parity test + behavioral corpus
//! (`tests/parity/`), run by `make verify-phase0`.

use std::collections::BTreeMap;
use std::fmt;
use std::sync::OnceLock;

use serde::de::Error as _;
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use serde_json::Value;

/// Canonical action grammar, embedded — single source of truth.
pub const SCHEMA_JSON: &str = include_str!("../../../schemas/action.v1.schema.json");

/// Compiled canonical schema validator (draft auto-detected from `$schema`).
pub fn validator() -> &'static jsonschema::Validator {
    static V: OnceLock<jsonschema::Validator> = OnceLock::new();
    V.get_or_init(|| {
        let schema: Value =
            serde_json::from_str(SCHEMA_JSON).expect("embedded canonical schema is valid JSON");
        jsonschema::options()
            .build(&schema)
            .expect("embedded canonical schema compiles")
    })
}

/// Why a line was rejected. `code()` is stable across engines for reporting.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ContractError {
    /// Not even JSON.
    Json(String),
    /// JSON, but violates the canonical schema.
    Schema(String),
    /// Schema-valid but not representable in the typed contract (should be
    /// impossible for the bounded v1 grammar; treated as rejection, never panic).
    Type(String),
}

impl ContractError {
    pub fn code(&self) -> &'static str {
        match self {
            Self::Json(_) => "json",
            Self::Schema(_) => "schema",
            Self::Type(_) => "type",
        }
    }
}

impl fmt::Display for ContractError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Json(m) | Self::Schema(m) | Self::Type(m) => f.write_str(m),
        }
    }
}

impl std::error::Error for ContractError {}

/// The ONLY sanctioned entry point from untrusted JSONL text to typed actions.
pub fn parse_json(line: &str) -> Result<Action, ContractError> {
    let value: Value = serde_json::from_str(line).map_err(|e| ContractError::Json(e.to_string()))?;
    if let Some(err) = validator().iter_errors(&value).next() {
        return Err(ContractError::Schema(err.to_string()));
    }
    serde_json::from_value(value).map_err(|e| ContractError::Type(e.to_string()))
}

/// Schema version marker: accepts exactly the integer 1, nothing coercible.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct V1;

impl Serialize for V1 {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.serialize_u8(1)
    }
}

impl<'de> Deserialize<'de> for V1 {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        let n = u64::deserialize(d)?;
        if n == 1 {
            Ok(V1)
        } else {
            Err(D::Error::custom("v must be the integer 1"))
        }
    }
}

mod d {
    use super::NameMatch;
    pub fn count() -> u8 {
        1
    }
    pub fn amount() -> u8 {
        3
    }
    pub fn timeout_ms() -> u32 {
        15_000
    }
    pub fn ttl_ms() -> u32 {
        3_000
    }
    pub fn steps() -> u8 {
        1
    }
    pub fn name_match() -> NameMatch {
        NameMatch::Exact
    }
}

// ---------------------------------------------------------------------------
// Targets
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "by", rename_all = "lowercase")]
pub enum Target {
    Ref(RefTarget),
    Selector(SelectorTarget),
    Pixel(PixelTarget),
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RefTarget {
    pub n: u16,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum NameMatch {
    Exact,
    Contains,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SelectorTarget {
    pub app: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub role: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub name: Option<String>,
    #[serde(default = "d::name_match")]
    pub name_match: NameMatch,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub index: Option<u16>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PixelTarget {
    pub x: u32,
    pub y: u32,
    #[serde(default)]
    pub display: u32,
    /// UNTRUSTED grounder hint. Authorization is executor-stamped evidence.
    pub confidence: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Point {
    pub x: u32,
    pub y: u32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rect {
    pub x: u32,
    pub y: u32,
    pub w: u32,
    pub h: u32,
}

// ---------------------------------------------------------------------------
// Actions — internally tagged on "op"; every payload denies unknown fields,
// so smuggled envelope keys (gate_override, risk, provenance, ...) are rejected.
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "lowercase")]
pub enum Action {
    Press(PressArgs),
    Type(TypeArgs),
    Focus(FocusArgs),
    Scroll(ScrollArgs),
    Hotkey(HotkeyArgs),
    Open(OpenArgs),
    Cli(CliArgs),
    Wait(WaitArgs),
    Say(SayArgs),
    Annotate(AnnotateArgs),
    Ask(AskArgs),
    Skill(SkillArgs),
    Undo(UndoArgs),
    Done(DoneArgs),
    Fail(FailArgs),
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PressArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub target: Target,
    #[serde(default = "d::count")]
    pub count: u8,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TypeArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub text: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub target: Option<Target>,
    #[serde(default)]
    pub clear_first: bool,
    #[serde(default)]
    pub submit: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FocusArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub target: Target,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Direction {
    Up,
    Down,
    Left,
    Right,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ScrollArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub direction: Direction,
    #[serde(default = "d::amount")]
    pub amount: u8,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub target: Option<Target>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct HotkeyArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub keys: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct OpenArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub app: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CliArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub argv: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cwd: Option<String>,
    #[serde(default = "d::timeout_ms")]
    pub timeout_ms: u32,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stdin: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WaitArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub ms: u32,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SayArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub text: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Shape {
    Circle,
    Arrow,
    Box,
    Label,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AnnotateArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub shape: Shape,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub target: Option<Target>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub point: Option<Point>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub rect: Option<Rect>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub label: Option<String>,
    #[serde(default = "d::ttl_ms")]
    pub ttl_ms: u32,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Gate {
    Send,
    Delete,
    Pay,
    Credentials,
    Destructive,
    Other,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AskArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub question: String,
    pub gate: Gate,
}

/// Skill param values: scalars only, no nested structures (deterministic replay).
/// Untagged order matters: Bool before Int so `true` never becomes 1.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(untagged)]
pub enum ParamValue {
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(String),
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SkillArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub name: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub version: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub params: Option<BTreeMap<String, ParamValue>>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct UndoArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    #[serde(default = "d::steps")]
    pub steps: u8,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DoneArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub summary: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FailArgs {
    pub v: V1,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub reason: String,
    #[serde(default)]
    pub retryable: bool,
}

impl Action {
    pub fn op_name(&self) -> &'static str {
        match self {
            Self::Press(_) => "press",
            Self::Type(_) => "type",
            Self::Focus(_) => "focus",
            Self::Scroll(_) => "scroll",
            Self::Hotkey(_) => "hotkey",
            Self::Open(_) => "open",
            Self::Cli(_) => "cli",
            Self::Wait(_) => "wait",
            Self::Say(_) => "say",
            Self::Annotate(_) => "annotate",
            Self::Ask(_) => "ask",
            Self::Skill(_) => "skill",
            Self::Undo(_) => "undo",
            Self::Done(_) => "done",
            Self::Fail(_) => "fail",
        }
    }

    /// Deterministic canonical form: defaults filled, None fields omitted.
    pub fn canonical_json(&self) -> String {
        serde_json::to_string(self).expect("typed actions always serialize")
    }
}

/// Free-function alias used by the CLI (keeps call sites engine-agnostic).
pub fn canonical_json_of(action: &Action) -> String {
    action.canonical_json()
}

#[cfg(test)]
mod tests {
    use super::*;

    const GOLDEN: &str = include_str!("../../../examples/actions/golden.jsonl");
    const ATTACK: &str = include_str!("../../../examples/actions/attack.jsonl");

    #[test]
    fn golden_lines_all_parse() {
        for (i, line) in GOLDEN.lines().enumerate() {
            let a = parse_json(line).unwrap_or_else(|e| panic!("golden line {}: {e}", i + 1));
            assert!(!a.op_name().is_empty());
        }
    }

    #[test]
    fn attack_lines_all_rejected() {
        for (i, line) in ATTACK.lines().enumerate() {
            assert!(
                parse_json(line).is_err(),
                "attack line {} was accepted — safety floor breach",
                i + 1
            );
        }
    }

    #[test]
    fn roundtrip_canonical_is_stable() {
        for line in GOLDEN.lines() {
            let a = parse_json(line).unwrap();
            let b = parse_json(&a.canonical_json()).unwrap();
            assert_eq!(a, b);
        }
    }

    #[test]
    fn unknown_envelope_key_rejected() {
        let err = parse_json(r#"{"v":1,"op":"wait","ms":10,"gate_override":true}"#).unwrap_err();
        assert_eq!(err.code(), "schema");
    }

    #[test]
    fn unknown_nested_key_rejected() {
        let err = parse_json(
            r#"{"v":1,"op":"press","target":{"by":"ref","n":1,"auto_confirm":true}}"#,
        )
        .unwrap_err();
        assert_eq!(err.code(), "schema");
    }

    #[test]
    fn version_must_be_exactly_one() {
        assert!(parse_json(r#"{"v":2,"op":"wait","ms":10}"#).is_err());
        assert!(parse_json(r#"{"v":true,"op":"wait","ms":10}"#).is_err());
        assert!(parse_json(r#"{"op":"wait","ms":10}"#).is_err());
    }

    #[test]
    fn unknown_op_rejected() {
        assert!(parse_json(r#"{"v":1,"op":"eval","code":"rm -rf /"}"#).is_err());
        assert!(parse_json(r#"{"v":1,"op":"set_mode","mode":"drive"}"#).is_err());
    }

    #[test]
    fn r1_annotate_needs_location() {
        assert!(parse_json(r#"{"v":1,"op":"annotate","shape":"circle"}"#).is_err());
        assert!(parse_json(
            r#"{"v":1,"op":"annotate","shape":"circle","point":{"x":1,"y":2}}"#
        )
        .is_ok());
    }

    #[test]
    fn r2_selector_needs_role_or_name() {
        assert!(parse_json(
            r#"{"v":1,"op":"focus","target":{"by":"selector","app":"FixtureMail"}}"#
        )
        .is_err());
        assert!(parse_json(
            r#"{"v":1,"op":"focus","target":{"by":"selector","app":"FixtureMail","name":"Send"}}"#
        )
        .is_ok());
    }

    #[test]
    fn r3_hotkey_keys_unique() {
        assert!(parse_json(r#"{"v":1,"op":"hotkey","keys":["ctrl","ctrl"]}"#).is_err());
    }

    #[test]
    fn strict_no_coercion() {
        assert!(parse_json(r#"{"v":1,"op":"press","target":{"by":"ref","n":"7"}}"#).is_err());
        assert!(parse_json(r#"{"v":1,"op":"type","text":"x","submit":"yes"}"#).is_err());
    }

    #[test]
    fn defaults_are_filled() {
        let a = parse_json(r#"{"v":1,"op":"press","target":{"by":"ref","n":7}}"#).unwrap();
        let c = a.canonical_json();
        assert!(c.contains(r#""count":1"#), "canonical: {c}");
        let u = parse_json(r#"{"v":1,"op":"undo"}"#).unwrap();
        assert!(u.canonical_json().contains(r#""steps":1"#));
    }

    #[test]
    fn pixel_confidence_int_canonicalizes_to_float() {
        let a = parse_json(
            r#"{"v":1,"op":"press","target":{"by":"pixel","x":1,"y":2,"confidence":1}}"#,
        )
        .unwrap();
        assert!(a.canonical_json().contains(r#""confidence":1.0"#));
    }

    #[test]
    fn cli_argv_only_never_shell_string() {
        assert!(parse_json(r#"{"v":1,"op":"cli","argv":"rm -rf ~"}"#).is_err());
        assert!(parse_json(r#"{"v":1,"op":"cli","argv":["ls","-la"]}"#).is_ok());
    }
}
