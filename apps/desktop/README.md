# AXIOM Desktop — Mathematical Research Workspace

Visual client for the AXIOM Harness (Phase 1 / MVP). Architecture and
invariants: [ADR-0034](../../docs/adr/0034-axiom-desktop-tauri-client-and-persistent-jsonrpc-bridge.md).

```
React + TypeScript (src/)      UI, KaTeX rendering, history, fail-closed guarantee display
Tauri v2 + Rust (src-tauri/)   Least-privilege shell, persistent JSON-RPC bridge
AXIOM Harness — Python         python -m axiom.mcp_server (all mathematics & verification)
```

The desktop contains **no mathematics**: every result comes from the
harness, and a result is shown as verified only when its guarantee is a
mathematical-claim tier *and* `verification.passed` is `true`.

## Phase 1 features

- **Calculator** — solve, simplify/factor/expand, differentiate, integrate,
  limit, evaluate, compare, number theory
- **Results** — LaTeX, epistemic state, guarantee badge, verification and
  evidence panels, raw JSON
- **History** — local, re-openable, JSON evidence export
- **Engine Manager** — harness status, advertised MCP tools, stderr tail, restart

Investigations, Proof Graph, Verification, Notebooks and AI Research are
planned for later phases and appear disabled.

## Requirements

- Node.js 18+, Rust (stable), and the [Tauri v2 prerequisites](https://v2.tauri.app/start/prerequisites/)
- Python 3.10+ with AXIOM's dependencies (`pip install -e .` from the repo root)

## Development

```bash
cd apps/desktop
npm install
npm run tauri dev      # starts Vite + the Tauri window; debug builds use ../../src automatically
```

Environment overrides:

| Variable | Meaning | Default |
| --- | --- | --- |
| `AXIOM_PYTHON` | Python interpreter used to run the harness | `python` (Windows) / `python3` |
| `AXIOM_SRC` | Directory prepended to `PYTHONPATH` | repo `src/` in debug builds |
| `AXIOM_WORKSPACE` | Harness working directory (MCP sandbox root) | repo root (debug) / app-data `workspace/` (release) |
| `AXIOM_DESKTOP_TIMEOUT_SECS` | Per-request timeout; the harness is restarted on timeout | `120` |

## Tests

```bash
npm test                         # frontend: exact-integer JSON, argument building, fail-closed display
cd src-tauri && cargo test       # bridge: JSON-RPC matching + zero-mock round-trip with the real harness
```

Set `AXIOM_SKIP_HARNESS_TESTS=1` to skip the real-harness Rust test on
machines without Python.

## Building

```bash
npm run tauri build
```

The release bundle does **not** yet ship Python: the target machine needs a
Python with `axiom-math` installed (or `AXIOM_PYTHON` pointing at one).
Sidecar packaging is tracked as future work in ADR-0034.
