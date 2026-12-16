# Ascend

**They fall. We rise.** A local-first, cross-platform desktop AI agent — MIT
licensed, offline-capable, with a safety floor that is code, not prompts.

> Working title. Proposed rename: **Updraft** — the rising air that arrests a
> freefall. Same aviation family as the products we surpass, no collision with
> "Ascend"-branded data tooling. Rename is one commit; paths stay `ascend/`
> until decided. [VERIFY] trademark/name search not yet performed.

## Why this exists

Freefall (MIT, Swift+Python) proved the interaction model on macOS: talk, it
clicks; four modes; line-streamed execution; six-clock telemetry. OpenAI's
Skydive raised the bar on realtime voice+screen. Neither solves:

- **True cross-platform parity** — Windows UIA, macOS AX, Linux X11 *and*
  Wayland (portal/libei as a first-class problem), Intel + ARM.
- **An action firewall with provenance** — screen/web/email/file content is
  DATA, never instructions; hard human gates that keyword filters miss.
- **Transactional undo** — COW checkpoints + AX journal; crash ⇒ keys released.
- **Compiled skills** — record once, replay in milliseconds at zero LLM cost,
  with capability manifests and a shareable registry format.
- **Local-first realtime voice** — always-on live loop with no cloud dependency.
- **Time-travel debugging + eval-first engineering** — every run replayable;
  honest benchmarks rendered from committed raw runs.

## Status: Phase 0 (contracts + architecture)

What runs today: the canonical typed action grammar, its strict pydantic mirror,
its serde mirror with the schema embedded at compile time, a 90-case behavioral
parity corpus across three engines, skill-manifest validation, and two validator
CLIs. No agent loop yet — that's Phase 2, and it will be proven on FixtureApps.

## Quickstart (verify Phase 0)

Requires: Python ≥3.11, Rust (pinned by `rust-toolchain.toml`), make.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
make verify-phase0
```

Expected tail: `40 passed` (pytest), rust tests ok, `parity: OK 90/90` (both
CLIs), `canonical parity: OK (35 accepted actions identical across Rust/Python)`,
`PHASE 0 VERIFIED`.

## Read next

- [ADR-0001: the stack decision](docs/adr/0001-stack.md)
- [Threat model (one page)](docs/THREAT_MODEL.md)
- [Contract rules](schemas/README.md) · [Protocol design](docs/PROTOCOL.md)
- [Annotated repo tree](docs/REPO_TREE.md)

## Honesty policy

Latency numbers in docs are **targets until measured**; benchmarks render from
committed raw runs with methodology; every feature ships a "how to verify"
command. No telemetry. Keys in the OS keychain. Cloud models strictly opt-in.

## License

MIT — see [LICENSE](LICENSE). Freefall patterns adopted with credit (MIT).
