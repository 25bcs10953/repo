//! Behavioral parity: the shared corpus + expected verdicts must produce
//! identical accept/reject decisions in the Rust engine (canonical schema +
//! serde). The Python engines run the same corpus in tests/python and via
//! tools/validate_actions.py --expected.

use serde::Deserialize;

#[derive(Deserialize)]
struct Expected {
    line: usize,
    verdict: String,
    note: String,
}

const CORPUS: &str = include_str!("../../../tests/parity/corpus.jsonl");
const EXPECTED: &str = include_str!("../../../tests/parity/expected.json");

#[test]
fn corpus_verdicts_match_expected() {
    let expected: Vec<Expected> = serde_json::from_str(EXPECTED).expect("expected.json parses");
    let lines: Vec<&str> = CORPUS.lines().collect();
    assert_eq!(lines.len(), expected.len(), "corpus/expected length drift");

    let mut failures = Vec::new();
    for (i, (line, exp)) in lines.iter().zip(expected.iter()).enumerate() {
        assert_eq!(exp.line, i + 1, "expected.json line numbering drift");
        let got = if ascend_contracts::parse_json(line).is_ok() {
            "accept"
        } else {
            "reject"
        };
        if got != exp.verdict {
            failures.push(format!(
                "line {} ({}): expected {} got {}",
                exp.line, exp.note, exp.verdict, got
            ));
        }
    }
    assert!(failures.is_empty(), "parity failures:\n{}", failures.join("\n"));
}

#[test]
fn accepted_lines_canonicalize_stably() {
    for line in CORPUS.lines() {
        if let Ok(a) = ascend_contracts::parse_json(line) {
            let c = a.canonical_json();
            let b = ascend_contracts::parse_json(&c).expect("canonical form re-parses");
            assert_eq!(a, b, "canonical roundtrip drifted: {c}");
        }
    }
}
