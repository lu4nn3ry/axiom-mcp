# ADR-0034 — AXIOM Desktop: Tauri v2 Client over a Persistent JSON-RPC Bridge

- **Status:** Accepted
- **Date:** 2026-11-03
- **Relates-to:** [ADR-0001](0001-repositioning-mathtools-to-axiom-mcp.md) (repositioning away from MathTools Offline), [ADR-0003](0003-six-tier-guarantee-and-independent-verification.md) (guarantee hierarchy), [ADR-0018](0018-evidence-integrity-sandboxing-and-interface-alignment.md) (MCP sandbox), [ADR-0031](0031-exact-value-integrity-refutation-evidence-and-statistical-corrections.md) (exact integer integrity), [ADR-0033](0033-correcoes-seguranca-rate-limiting-mcp.md) (MCP resource guards)

## Context

AXIOM has two entry points: the CLI (developers) and the MCP stdio server
(agents). Researchers and students lack a visual workspace in which to run
calculations, read the guarantee each result actually earned, and keep an
auditable history.

The risk of a GUI is that it becomes a second mathematical engine (a return
to the old MathTools Offline) or that it *presents* results more strongly
than the harness certified them. Both would violate the project's core
directive: never present heuristic or raw computation as proven.

## Decision

1. **Monorepo client, not a fork.** The desktop lives in `apps/desktop/`
   (React + TypeScript frontend, Tauri v2 + Rust shell). It consumes the
   existing MCP contract (`tools/list`, `tools/call`, `MathResult.to_dict()`)
   and contains no mathematics of its own. `src/axiom/` is unchanged.

2. **One persistent harness process.** `src-tauri/src/bridge.rs` spawns a
   single `python -m axiom.mcp_server` child and exchanges line-delimited
   JSON-RPC 2.0 with it, instead of starting an interpreter per calculation.
   - Requests are **serialized** (mutex, one in flight). The harness emits
     transport errors from ADR-0033 (rate limit, oversized message, parse
     error) with `"id": null`; serialization makes their attribution exact.
   - A request exceeding the timeout (`AXIOM_DESKTOP_TIMEOUT_SECS`, default
     120 s) **kills** the child — it may be stuck in a runaway computation —
     and the next call respawns it (fail closed).
   - Only tool names advertised by the harness's own `tools/list` can be
     called; the webview cannot reach anything else through the bridge.
   - Configuration: `AXIOM_PYTHON` (interpreter), `AXIOM_SRC` (prepended to
     `PYTHONPATH`; defaults to the monorepo `src/` in debug builds),
     `AXIOM_WORKSPACE` (child working directory, which is the root the MCP
     file sandbox authorizes — repo root in dev, per-user app-data
     `workspace/` in release).

3. **Exact integers end-to-end.** JSON numbers above 2^53 are corrupted by
   both `f64` (Rust `serde_json::Value` without `arbitrary_precision`) and
   JavaScript `JSON.parse`. Therefore:
   - the bridge captures `result` as a `serde_json::value::RawValue` and
     forwards the harness's exact JSON **text** across Tauri IPC;
   - the frontend decodes it with `parseExactJson`, which keeps every unsafe
     integer literal as its exact decimal string (JSON.parse source-text
     access, with a lexical fallback for older webviews);
   - integer inputs above 2^53 are sent as decimal strings (the harness
     parses them with Python `int()`).
   This is covered by a zero-mock Rust test that factors 2^53 + 1 through
   the real harness and by frontend unit tests on both decoding paths.

4. **Fail-closed presentation.** `isVerifiedClaim()` displays a result as
   independently verified only if `ok`, the guarantee is one of the four
   mathematical-claim tiers, **and** `verification.passed === true`
   (mirroring `MathResult.__post_init__`). Everything else — heuristic,
   operational states, unknown guarantee strings, failed checks — gets an
   explicit "Not verified as a mathematical claim" banner. The epistemic
   state and guarantee are always shown; KaTeX renders engine LaTeX with
   `trust: false`.

5. **Least privilege in the shell.** The Tauri capability grants only
   `core:default`; no shell, fs, or process plugins. The CSP restricts
   scripts to `'self'`.

6. **Phased scope.** Phase 1 (this ADR) ships the Calculator (solve,
   simplify/factor/expand, differentiate, integrate, limit, evaluate,
   compare, number theory), LaTeX results, guarantee/verification/evidence
   panels, local history with JSON evidence export, and an Engine Manager.
   Investigations, Proof Graph, Verification audit, Notebooks and AI
   Research are visible in the navigation but disabled until their phase.

## Consequences

- AXIOM gains a third surface (CLI for developers, MCP for agents, Desktop
  for researchers) with no duplication of the mathematical core.
- **Packaging is not solved yet.** The MVP requires a Python with
  `axiom-math` installed (or the monorepo `src/` in dev). Bundling the
  harness as a Tauri sidecar (e.g. PyInstaller) and a strategy for large
  toolchains (Lean 4/Mathlib, SageMath, Julia) are deferred to a later ADR.
- History is stored in the webview's `localStorage` (MVP). Moving it to
  harness research sessions (ADR-0005) with revalidation on load is the
  Phase 2 target; exported evidence bundles are **unauthenticated** and
  must be revalidated by the harness before being trusted (ADR-0018).
- Serialized requests mean a long computation blocks subsequent ones until
  it finishes or times out; acceptable for a single-user workspace.
