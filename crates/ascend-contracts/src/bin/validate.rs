//! ascend-validate — validate JSONL action lines against the canonical contract.
//!
//! Usage:
//!   ascend-validate <file.jsonl | -> [--expected <expected.json>] [--canonical]
//!
//! Verdict per line: schema-valid AND typed-parse-successful => accept.
//! Output format is identical to tools/validate_actions.py so engines are diffable.
//! Exit codes: 0 = ran (and parity OK if --expected); 1 = parity mismatch or IO error.

use std::env;
use std::fs;
use std::io::{self, BufRead, Write};
use std::process::ExitCode;

use ascend_contracts::{canonical_json_of, parse_json};
use serde::Deserialize;

#[derive(Deserialize)]
struct Expected {
    line: usize,
    verdict: String,
    #[serde(default)]
    #[allow(dead_code)]
    note: Option<String>,
}

fn sanitize(msg: &str) -> String {
    let one_line = msg.replace(['\n', '\r'], " ");
    one_line.chars().take(160).collect()
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    let mut file: Option<String> = None;
    let mut expected_path: Option<String> = None;
    let mut canonical = false;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--expected" => {
                i += 1;
                expected_path = args.get(i).cloned();
                if expected_path.is_none() {
                    eprintln!("error: --expected needs a path");
                    return ExitCode::from(1);
                }
            }
            "--canonical" => canonical = true,
            other if !other.starts_with('-') && file.is_none() => file = Some(other.to_string()),
            other => {
                eprintln!("error: unknown argument {other}");
                return ExitCode::from(1);
            }
        }
        i += 1;
    }

    let Some(file) = file else {
        eprintln!("usage: ascend-validate <file.jsonl | -> [--expected <expected.json>] [--canonical]");
        return ExitCode::from(1);
    };

    let input: Box<dyn BufRead> = if file == "-" {
        Box::new(io::BufReader::new(io::stdin()))
    } else {
        match fs::File::open(&file) {
            Ok(f) => Box::new(io::BufReader::new(f)),
            Err(e) => {
                eprintln!("error: cannot open {file}: {e}");
                return ExitCode::from(1);
            }
        }
    };

    let expected: Option<Vec<Expected>> = match expected_path {
        Some(p) => match fs::read_to_string(&p)
            .map_err(|e| e.to_string())
            .and_then(|s| serde_json::from_str::<Vec<Expected>>(&s).map_err(|e| e.to_string()))
        {
            Ok(v) => Some(v),
            Err(e) => {
                eprintln!("error: cannot load expected verdicts: {e}");
                return ExitCode::from(1);
            }
        },
        None => None,
    };

    let stdout = io::stdout();
    let mut out = stdout.lock();
    let mut total = 0usize;
    let mut accepted = 0usize;
    let mut rejected = 0usize;
    let mut verdicts: Vec<&'static str> = Vec::new();

    for line in input.lines() {
        let line = match line {
            Ok(l) => l,
            Err(e) => {
                eprintln!("error: read failure: {e}");
                return ExitCode::from(1);
            }
        };
        total += 1;
        match parse_json(&line) {
            Ok(action) => {
                accepted += 1;
                verdicts.push("accept");
                if canonical {
                    let _ = writeln!(out, "{}", canonical_json_of(&action));
                } else {
                    let _ = writeln!(out, "line {total}: ok op={}", action.op_name());
                }
            }
            Err(err) => {
                rejected += 1;
                verdicts.push("reject");
                if !canonical {
                    let _ = writeln!(
                        out,
                        "line {total}: reject code={} msg={}",
                        err.code(),
                        sanitize(&err.to_string())
                    );
                }
            }
        }
    }

    let summary = format!("summary total={total} accepted={accepted} rejected={rejected}");
    if canonical {
        eprintln!("{summary}");
    } else {
        let _ = writeln!(out, "{summary}");
    }

    if let Some(expected) = expected {
        let mut mismatches = 0usize;
        if expected.len() != total {
            eprintln!(
                "parity: MISMATCH expected {} verdicts, got {total} lines",
                expected.len()
            );
            return ExitCode::from(1);
        }
        for (exp, got) in expected.iter().zip(verdicts.iter()) {
            if exp.verdict != *got {
                mismatches += 1;
                eprintln!(
                    "parity: MISMATCH line {} expected {} got {}",
                    exp.line, exp.verdict, got
                );
            }
        }
        if mismatches == 0 {
            let _ = writeln!(out, "parity: OK {total}/{total}");
        } else {
            let _ = writeln!(out, "parity: FAILED {mismatches}/{total}");
            return ExitCode::from(1);
        }
    }

    ExitCode::SUCCESS
}
