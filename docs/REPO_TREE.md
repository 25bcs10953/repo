# Ascend repository tree (annotated)

Legend: **[P0-now]** exists and runs today · **[P1]** lands in Phase 1 ·
**[P2]** Phase 2 · **[P3]** Phase 3 · **[P4]** Phase 4.
Planned paths are listed so contracts/CI can reference them early; they are
created with real code in their phase — no placeholder dirs, no TODO stubs.

```
ascend/
├── Cargo.toml                      [P0-now] workspace; pinned deps (serde, serde_json, jsonschema)
├── Cargo.lock                      [P0-now] committed lockfile
├── rust-toolchain.toml             [P0-now] pinned Rust 1.100.1
├── Makefile                        [P0-now] verify-phase0 + per-phase targets grow here
├── requirements-dev.txt            [P0-now] full transitive Python pin set
├── pytest.ini                      [P0-now]
├── LICENSE                         [P0-now] MIT
├── README.md                       [P0-now] pitch + quickstart; launch polish [P4]
│
├── schemas/                        single source of truth for typed contracts
│   ├── action.v1.schema.json       [P0-now] canonical action grammar (15 ops, 3 target kinds)
│   ├── skill.v1.schema.json        [P0-now] compiled-skill + capability-manifest format
│   ├── README.md                   [P0-now] invariants, rules R1–R4, versioning
│   ├── config.v1.schema.json       [P1] user config (modes, budgets, exclusions, providers)
│   ├── telemetry.v1.schema.json    [P2] six-clock event envelope
│   └── registry-entry.v1.schema.json [P3] community skill-registry entry (format now, server later)
│
├── crates/
│   ├── ascend-contracts/           [P0-now] embedded canonical schema + serde types + validator CLI
│   │   ├── src/lib.rs              Action/Target enums, strict parse_json, unit tests
│   │   ├── src/bin/validate.rs     ascend-validate CLI (JSONL, --expected, --canonical)
│   │   └── tests/parity.rs         shared-corpus behavioral parity
│   ├── ascend-core/                [P1] firewall (provenance/taint), safety gate, IPC server,
│   │                               dead-man watchdog, six-clock telemetry writer
│   ├── ascend-ax/                  [P1] AX trait + backends: macos-ax, windows-uia, linux-atspi;
│   │                               element refs (#N), pre-action re-validation, selector matching
│   ├── ascend-capture/             [P1] change-gated capture: screencapturekit / graphics-capture /
│   │                               x11 / pipewire-portal; semantic frame-diff (idle = zero work)
│   ├── ascend-input/               [P2] executor: AX-first actuation, pixel fallback lane,
│   │                               held-key registry, Esc×2 kill, user-input-wins arbiter
│   ├── ascend-undo/                [P2] COW file checkpoints + AX state journal, 1-click rollback
│   ├── ascend-hud/                 [P2] Tauri 2 app: click-through overlay, confirm pills, Guide ink;
│   │                               native layer-shell fallback backend (Wayland)
│   ├── ascend-skills/              [P3] recorder → compiler → deterministic replay, drift fallback
│   ├── ascend-session/             [P3] virtual workspaces: Xvfb/headless compositor, Windows
│   │                               desktop objects, macOS per-app AX sessions; scheduler + budgets
│   └── ascend-mcp/                 [P1] MCP server (stdio + token HTTP) and MCP client (Context Bridge)
│
├── brain/                          Python sidecar (thin orchestration, never the safety floor)
│   ├── pyproject.toml              [P0-now]
│   ├── ascend_brain/
│   │   ├── contracts.py            [P0-now] strict pydantic mirror + parity guards
│   │   ├── skills.py               [P0-now] skill import gate (schema + capability cross-checks)
│   │   ├── planner.py              [P2] streamed one-JSON-per-line planner loop
│   │   ├── decider.py              [P2] bounded judgments (for me? done? risky? stale?)
│   │   ├── instant.py              [P2] instant-command grammar (<10 ms lane, same gate)
│   │   ├── providers/              [P2] fake (offline demo), ollama, llama.cpp, vllm, openai-compatible;
│   │   │                           cloud adapters strictly opt-in with consent + spend ceilings
│   │   ├── voice/                  [P3] whisper.cpp ASR client, Piper/Kokoro TTS, barge-in,
│   │   │                           push-to-talk + always-on local live loop
│   │   └── bridge.py               [P3] Context Bridge: CLI/fs/API/MCP-before-UI routing
│   └── tests/                      [P2+] planner/decider unit tests with fake providers
│
├── fixtures/                       offline e2e targets (no network, no keys)
│   ├── fixtureapp-linux/           [P1] GTK/AT-SPI FixtureApp (Xvfb + Wayland headless in CI)
│   ├── fixtureapp-macos/           [P1] SwiftUI FixtureApp (AX-complete)
│   └── fixtureapp-windows/         [P1] WinUI/WPF FixtureApp (UIA-complete)
│
├── evals/                          [P3] eval-first engineering
│   ├── tasks/                      OSWorld-style task suite + per-OS FixtureApp workflows
│   ├── grounding/                  pixel-lane grounding eval set
│   ├── latency/                    p50/p95 CI gates (budgets from ADR-0001)
│   └── run.py                      harness; raw runs committed; BENCHMARKS.md rendered [P4]
│
├── tools/
│   ├── validate_actions.py         [P0-now] Python validator CLI (pydantic | jsonschema engines)
│   ├── build_corpus.py             [P0-now] regenerates the 90-case parity corpus
│   └── canonical_diff.py           [P0-now] Rust↔Python canonical-form diff
│
├── tests/
│   ├── parity/                     [P0-now] corpus.jsonl + expected.json (three engines)
│   └── python/                     [P0-now] contracts, schema parity, skills, meta tests
│
├── examples/
│   ├── actions/golden.jsonl        [P0-now] FixtureMail compose workflow (10 valid lines)
│   ├── actions/attack.jsonl        [P0-now] injection/smuggling attempts (10 rejected lines)
│   └── skills/compose_reply.v1.json [P0-now] example compiled skill + manifest
│
└── docs/
    ├── adr/0001-stack.md           [P0-now] this stack decision
    ├── THREAT_MODEL.md             [P0-now] one-page threat model
    ├── REPO_TREE.md                [P0-now] this file
    ├── PROTOCOL.md                 [P0-now] WS/JSONL protocol design (implemented P1/P2)
    ├── ARCHITECTURE.md             [P2] component map + data flow
    ├── SKILLS.md                   [P3] skill authoring + registry format guide
    ├── BENCHMARKS.md               [P4] rendered from committed raw runs, honest methodology
    └── LAUNCH.md                   [P4] demo script, HN post draft, assets
```

## Dependency direction (enforced by review, later by CI)

```
ascend-contracts ◄── ascend-core ◄── ascend-hud
        ▲                ▲
        │                ├── ascend-ax / ascend-capture / ascend-input / ascend-undo
        │                └── ascend-skills / ascend-session / ascend-mcp
        └── brain (pydantic mirror; parity-tested, never imported by Rust)
```

Nothing imports the brain. The core never fetches remote schemas or resources
at runtime (jsonschema crate built with `default-features = false`).
