# ADR-0001: Rust core + Tauri HUD + Python brain sidecar

- **Status:** Accepted (Phase 0)
- **Date:** 2026-12-16
- **Deciders:** founding engineering (solo-dev feasible)
- **Supersedes:** none

## Context

Ascend is an MIT-licensed, local-first desktop agent that must reach **true parity
on Windows, macOS, Linux X11 and Linux Wayland, on Intel and ARM** (P0.1). The
safety floor — action firewall, provenance/taint tracking, confirmation gates,
transactional undo, dead-man switch — **must be code, not prompts**, and must be
identical on every OS. Latency targets are aggressive (instant command <10 ms,
skill replay <50 ms/step, AX find+act <150 ms, idle ≈0% CPU) and everything must
build and test offline with free models on a 16 GB laptop.

### What we verified in Freefall (grounding, not invention)

Inspected `github.com/walidboulanouar/freefall` README on 2026-12-16. Confirmed:

- Swift menu-bar app (macOS 14+, Apple Silicon only; Intel unsupported) + Python
  brain over `ws://127.0.0.1:8765/v1/session`; MIT; Windows MSI / Linux AppImage
  in rough preview; unsigned (Gatekeeper "Open Anyway" flow).
- Four modes (Dry-run / Background / Drive / Guide); Live mode preview is
  **cloud-only** (`gemini-live`, `openai-realtime`); local STT explicitly disables
  Live. Esc×2 within 1 s stops everything; user input pauses/preempts.
- Planner streams one command per line; each line executes as it completes.
  Grammar is **text lines** (`click X Y`, `press #N`, `type #N "text"`, …), not
  typed JSON. Instant commands bypass models (~1 ms) through the same gate.
- Change-gated, timestamped, downscaled ScreenCaptureKit streaming; per-app
  capture exclusion; Private mode masks everything outside one app; password
  fields never read.
- AX elements exposed as `#N`; **pre-action re-validation refuses changed
  elements**. Optional Dexter-1 pointer lane (~0.95 s/step M1 Pro MLX, ~0.13 s
  on a 4090 — their numbers, single runs, not our benchmarks).
- Six clocks (observation/transport/inference/dispatch/app-response/feedback) to
  local JSONL; `replay`/`bench`; offline FixtureApp e2e; scripted demo provider
  (`fake:demo`); MCP server (stdio + token-auth HTTP); keys in login Keychain,
  handed to the brain as environment, never files/logs; loopback-only local
  whisper server with redirects/proxies refused.

Skydive specifics (continuous video+audio, mid-task steering, annotations,
high-speed execution) are taken from the task brief and Freefall's comparison
table (macOS-only, closed, ChatGPT Pro from $100/mo, Dec 2026).
**[VERIFY]** Skydive is closed-source; we cannot inspect it. All Skydive claims
are secondary-source and treated as product requirements, not architecture facts.

**Patterns we adopt wholesale:** line-streamed execution, four modes, bounded
decision judgments, instant-command lane, change-gated capture, `#N` + re-validation,
Esc×2, six clocks, FixtureApp, demo provider, MCP, keychain-only keys.
**What we deliberately change:** typed JSONL contracts instead of text lines;
one cross-platform safety floor instead of a macOS-only one; local-first Live.

## Decision

**One Rust workspace core + a Tauri 2 click-through HUD + a thin Python brain
sidecar, speaking JSONL over a token-authenticated loopback WebSocket.**

```
┌────────────────────────── Rust core (one process, one safety floor) ─────────────────────────┐
│ capture (change-gated) · AX abstraction · Action Firewall (provenance/taint) · executor      │
│ undo journal (COW + AX state) · six-clock telemetry · skill replay · session scheduler       │
│ WS server ws://127.0.0.1:8765/v1/session (token) · MCP server (stdio + token HTTP)           │
└───────────────▲──────────────────────────────────────────────▲───────────────────────────────┘
                │ JSONL frames (typed contracts)               │ HUD commands (draw/confirm)
┌───────────────┴───────────────┐              ┌───────────────┴───────────────┐
│ Python brain sidecar          │              │ Tauri 2 HUD (Rust host +      │
│ planner orchestration, model  │              │ webview): transparent,        │
│ adapters (Ollama/llama.cpp/   │              │ click-through overlay,        │
│ vLLM HTTP), ASR/TTS glue,     │              │ confirmations, Guide ink      │
│ eval harness                  │              └───────────────────────────────┘
└───────────────────────────────┘
```

1. **Rust core owns everything safety-critical and latency-critical.** Capture,
   AX, firewall, executor, undo, telemetry, skill replay, IPC. One implementation
   of the safety floor, audited once, shipped everywhere. `serde` types +
   the canonical JSON Schema (embedded via `include_str!`) gate every inbound
   line; malformed output can never reach the executor. Memory safety without a
   GC matters for a process that holds OS input injection handles.
2. **Python brain is thin orchestration, not compute.** Heavy inference runs in
   native local servers (whisper.cpp server, llama.cpp/Ollama/vLLM over HTTP) —
   the same pattern Freefall validated. Python iterates fastest on planner
   prompts, model adapters and the eval harness; it never touches input injection
   and never holds the safety floor. If the brain dies, the core halts safely
   (dead-man switch), it does not improvise.
3. **Tauri 2 for the HUD** (transparent, always-on-top, click-through overlay +
   confirmation pills + Guide ink). Tauri's host is Rust, so the HUD shares the
   core's process language and can embed the core library directly; the webview
   is for drawing, not for logic. **[VERIFY]** per-OS click-through and
   transparency behavior must be proven in Phase 2 spikes (see Risks).
4. **Contracts:** `schemas/action.v1.schema.json` is canonical (this repo,
   Phase 0). Rust validates against the embedded file *and* parses to serde
   types; Python mirrors in strict pydantic; a 90-case behavioral corpus plus
   structural parity tests run in CI across all three engines. Skill manifests
   (`skill.v1.schema.json`) are designed now so the registry format is stable
   before any server exists.

## Alternatives considered

### A. Freefall's stack: Swift menu-bar app + Python brain — **rejected**

- Swift is first-class only on macOS. Windows/Linux Swift exists but its
  ecosystem for UIAutomation, AT-SPI, PipeWire and tray/overlay UI is thin;
  P0.1 parity would mean rewriting the app shell per OS anyway.
- The executor/safety code would live in Swift (as in Freefall) — a **second**
  safety-floor implementation to audit, on the OS where it matters least for
  parity. We want *one* floor in *one* memory-safe language.
- Freefall's macOS-only AX/ScreenCaptureKit code is not reusable on other OSes;
  adopting their stack adopts their platform ceiling.
- We keep their *patterns* (above) with credit; the MIT license makes this clean.

### B. Pure Rust (no Python sidecar) — **rejected for now, revisitable**

- Planner/eval iteration speed and the ASR/TTS glue ecosystem favor Python.
- Inference is already out-of-process (native servers), so Python's runtime cost
  is orchestration-only; the latency-critical path never enters Python.
- Revisit if the brain grows into a liability; the WS contract makes the brain
  replaceable without touching the core (this is a feature, not an accident).

### C. Python-only core (Freefall brain extended to execute) — **rejected**

- GIL + GC pauses against a <10 ms instant-command budget and idle ≈0% CPU;
  three OS input APIs via ctypes/cffi is a memory-safety audit nightmare for
  the process holding injection handles.

### D. Electron/Tauri-with-Node core — **rejected**

- Idle RAM/CPU and packaging weight; Node core fails the latency floor story.
  Tauri is chosen precisely because its host is Rust.

## OS strategy and graceful-degradation matrix

The AX abstraction is one Rust trait (`ascend-ax`, Phase 1) with per-OS backends.
All API names below are real, but exact capability/permission behavior must be
proven by spikes; anything not yet spike-verified is marked **[VERIFY]**.

| Capability | macOS (14+, Intel+ARM) | Windows 10/11 (x64+ARM64) | Linux X11 | Linux Wayland |
|---|---|---|---|---|
| Screen capture | ScreenCaptureKit | Windows.Graphics.Capture **[VERIFY]** per-monitor/per-window on ARM64 | XGetImage/XShm | PipeWire via xdg-desktop-portal RemoteDesktop/ScreenCast **[VERIFY]** |
| AX tree | AXUIElement | UIAutomation (COM) | AT-SPI2 (D-Bus) | AT-SPI2 (D-Bus) — works under Wayland **[VERIFY]** per-app coverage |
| Input (Background, pointer never moves) | AX actions + targeted CGEvent post | UIA patterns (Invoke/Value) + SendMessage to target **[VERIFY]** | XTest + AT-SPI actions | libei via portal RemoteDesktop **[VERIFY]**; AT-SPI actions where exposed |
| Input (Drive, real cursor) | CGEvent | SendInput | XTest | libei **[VERIFY]** |
| HUD overlay | NSWindow via Tauri, click-through **[VERIFY]** | layered window via Tauri **[VERIFY]** | X11 shape/input-pass-through **[VERIFY]** | wlr-layer-shell on wlroots **[VERIFY]**; GNOME: no layer-shell → degraded HUD (see below) |
| Kill switch / input watch | CGEventTap listen-only | low-level hooks | XRecord/XInput2 **[VERIFY]** | portal/libei session + compositor shortcuts **[VERIFY]** |

**Wayland is a first-class hard problem, not an afterthought:** the trait is
designed around portal sessions (capture + input arrive together through
RemoteDesktop), not around "X11 calls that happen to work". Degradation is
explicit and surfaced in the HUD: e.g. GNOME Wayland today gets capture+input
via portal but a degraded HUD (no arbitrary positioned click-through overlay
without an extension **[VERIFY]**) — Guide ink falls back to a compact
always-on-top window; the agent never silently drops a safety surface.
Per-OS capability probes ship as `ascend doctor` (Phase 1), Freefall-style.

Implementation order inside P0 (stated default, not a parity retreat):
Linux/X11 (CI-able headless) → macOS (richest AX) → Windows UIA → Wayland
hardening. Wayland abstractions exist from day one; every phase's eval suite
runs the per-OS FixtureApps so parity is measured, not claimed.

## Latency budgets (targets — honestly unmeasured at Phase 0)

| Path | Target | Gate introduced |
|---|---|---|
| instant command (grammar lane) | <10 ms | Phase 2 CI |
| compiled skill replay | <50 ms/step | Phase 3 CI |
| AX find + act | <150 ms | Phase 2 CI |
| local grounded step (VLM lane) | <400 ms | Phase 3 CI |
| end-of-speech → first action (local) | <900 ms | Phase 3 CI |
| idle | ≈0% CPU (change-gated, event-driven) | Phase 2 CI |

These are design targets, not results. BENCHMARKS.md (Phase 4) renders from
committed raw runs with methodology; no marketing multipliers. Freefall's
published pointer-lane numbers (~0.95 s M1 Pro / ~0.13 s 4090) suggest our
<400 ms local grounded target needs a small grounder on modest hardware —
we will publish whatever we actually measure, including misses.

## Consequences

- **Positive:** one audited safety floor; cross-platform parity is an engineering
  task, not a rewrite; typed contracts end-to-end; brain replaceable; offline
  tests with fake providers; idle cost near zero (event-driven Rust core).
- **Negative / costs:** three-language repo (Rust, Python, TS for HUD views);
  Tauri overlay behavior is the riskiest unknown (below); Python sidecar
  packaging needs python-build-standalone or uv-managed runtime **[VERIFY]**;
  macOS notarization / Windows signing cost money — ship unsigned previews with
  explicit instructions (Freefall does this) until the project can afford certs.
- **Solo-dev feasibility:** no paid services to build/test; CI runs Linux
  headless (Xvfb FixtureApp) + macOS runners for AX spikes; Windows via manual
  matrix until CI minutes allow.

## Risks and mitigations (top 5)

1. **Tauri click-through/transparency per OS [VERIFY]** → Phase 2 spike before
   any HUD feature; HUD sits behind a trait; plan B is a small native overlay
   (gtk-layer-shell on wlroots, NSWindow on macOS, layered Win32 window) with
   the same draw protocol. The HUD is replaceable; the floor is not.
2. **Wayland input/capture fragmentation [VERIFY]** → portal-first design;
   per-compositor capability probe; explicit degraded modes in `doctor`.
3. **Local model latency on 16 GB laptops** → cascade (instant grammar → skill →
   grounder → local planner → cloud only with consent); publish real numbers.
4. **Python sidecar supply chain** → pinned deps (this repo pins the full
   transitive set), no runtime downloads, keys never in brain files.
5. **Scope creep** → phase gates with acceptance commands; P1/P2 features have
   formats designed now (skills, registry) but servers built later.

## Verification (this ADR's claims that are checkable today)

```bash
make verify-phase0   # contracts, parity, corpora — the typed-contract claim is executable
```
