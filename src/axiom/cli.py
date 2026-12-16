"""Command-line interface for AXIOM (``axiom`` / ``math``).

Provides composable mathematical commands with traceable evidence and
independent verification, plus ``axiom mcp`` to launch the MCP stdio server.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from axiom.contract import EpistemicState, Guarantee, MathResult, error_result
from axiom.core import Axiom
from axiom.mcp_server import run_stdio_server
from axiom.setup_agent import configure_clients, run_doctor


def render_box(result: MathResult) -> str:
    """Render a :class:`MathResult` in a clean REA-style evidence box."""
    rows: list[tuple[str, str]] = [
        (result.kind.replace("_", " ").title(), result.input),
    ]
    if not result.ok:
        rows.append(("Status", "ERROR"))
        rows.append(("Error", str(result.error or "unknown error")))
    else:
        rows.append(("Result", result.value_str))
        if result.latex:
            rows.append(("LaTeX", result.latex))
        if result.evidence:
            eng_label = f"{result.evidence.engine} {result.evidence.engine_version}".strip()
            rows.append(("Engine", eng_label))
            if result.evidence.method:
                rows.append(("Method", result.evidence.method))
        if result.verification:
            ver_status = "PASSED" if result.verification.passed else "FAILED"
            rows.append(
                ("Verification", f"{result.verification.kind}: {ver_status}")
            )
            if result.verification.detail:
                rows.append(("Detail", result.verification.detail))
        state = result.epistemic_state
        rows.append(("Epistemic State", state.value.upper()))

        g_val = result.guarantee.value.upper()
        if state == EpistemicState.REFUTATION:
            rows.append(("Guarantee", "[REFUTED] DISPROVEN"))
        elif state == EpistemicState.PROOF:
            rows.append(("Guarantee", f"[VERIFIED] {g_val}"))
        elif state == EpistemicState.APPROXIMATION:
            rows.append(("Guarantee", f"[APPROXIMATE] {g_val}"))
        elif result.guarantee == Guarantee.SAMPLED_VISUALIZATION:
            rows.append(("Guarantee", f"[SAMPLED] {g_val}"))
        else:
            rows.append(("Guarantee", f"[UNVERIFIED] {g_val}"))

        if result.kind == "compare" and isinstance(result.value, dict):
            equiv = result.value.get("equivalent", False)
            approx = result.value.get("approximately_equal", False)
            rows.append(("Invariant", f"equivalent={equiv}, approximately_equal={approx}"))
        elif result.kind == "plot":
            rows.append(("Security", "Path authorized within project root"))

        for warn in result.warnings:
            rows.append(("Warning", warn))
        if result.evidence:
            for lim in result.evidence.limitations:
                rows.append(("Limitation", lim))

    key_width = max(len(k) for k, _ in rows)
    formatted_lines: list[str] = []
    for k, v in rows:
        sublines = str(v).splitlines() or [""]
        formatted_lines.append(f"{k:<{key_width}}  {sublines[0]}")
        for extra in sublines[1:]:
            formatted_lines.append(f"{'':<{key_width}}  {extra}")

    inner_width = max(max(len(line) for line in formatted_lines), 60)
    hdr = f" AXIOM · {result.kind} "
    fill_len = max(0, inner_width - len(hdr))
    top = "┌─" + hdr + "─" * fill_len + "─┐"
    bot = "└─" + "─" * (len(hdr) + fill_len) + "─┘"
    body = [f"│ {line:<{inner_width}} │" for line in formatted_lines]
    return "\n".join([top, *body, bot])


def _parse_range(spec: str) -> tuple[float, float]:
    parts = spec.split(":")
    if len(parts) != 2:
        raise ValueError(f"range must be 'min:max', got {spec!r}")
    return float(parts[0]), float(parts[1])


def build_parser(exit_on_error: bool = True) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="axiom",
        description=(
            "AXIOM — Mathematical Reasoning Engine. "
            "One MCP & CLI for mathematical computation, exploration, and verification."
        ),
        exit_on_error=exit_on_error,
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )
    parser.add_argument(
        "--plain",
        action="store_true",
        help="Emit plain text instead of a Unicode evidence box.",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    # parse
    p_parse = sub.add_parser("parse", help="Parse an expression or equation into a canonical AST.")
    p_parse.add_argument("expression")
    p_parse.add_argument(
        "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
    )
    p_parse.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # solve
    p_solve = sub.add_parser("solve", help="Solve an equation or ';'-separated system and verify roots.")
    p_solve.add_argument("expression")
    p_solve.add_argument("-v", "--variable", help="Variable(s) to solve for.")
    p_solve.add_argument(
        "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
    )
    p_solve.add_argument("-e", "--engine", help="Engine name (sympy, numeric).")
    p_solve.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # simplify / factor / expand
    for cmd_name, help_text in (
        ("simplify", "Simplify a mathematical expression and verify equivalence."),
        ("factor", "Factor a polynomial/algebraic expression and verify equivalence."),
        ("expand", "Expand a mathematical expression and verify equivalence."),
    ):
        p_alg = sub.add_parser(cmd_name, help=help_text)
        p_alg.add_argument("expression")
        p_alg.add_argument(
            "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
        )
        p_alg.add_argument("-e", "--engine", help="Engine name.")
        p_alg.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # differentiate
    p_diff = sub.add_parser("differentiate", aliases=["diff"], help="Differentiate an expression.")
    p_diff.add_argument("expression")
    p_diff.add_argument("-v", "--variable", help="Differentiation variable (default: x).")
    p_diff.add_argument("-n", "--order", type=int, default=1, help="Derivative order (default: 1).")
    p_diff.add_argument(
        "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
    )
    p_diff.add_argument("-e", "--engine", help="Engine name.")
    p_diff.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # integrate
    p_int = sub.add_parser("integrate", help="Compute an indefinite or definite integral.")
    p_int.add_argument("expression")
    p_int.add_argument("-v", "--variable", help="Integration variable (default: x).")
    p_int.add_argument("--from", dest="lower", help="Lower limit for definite integral.")
    p_int.add_argument("--to", dest="upper", help="Upper limit for definite integral.")
    p_int.add_argument(
        "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
    )
    p_int.add_argument("-e", "--engine", help="Engine name (sympy, numeric).")
    p_int.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # limit
    p_lim = sub.add_parser("limit", help="Compute the limit of an expression.")
    p_lim.add_argument("expression")
    p_lim.add_argument("-v", "--variable", help="Variable (default: x).")
    p_lim.add_argument("--to", dest="point", default="0", help="Point approached (default: 0).")
    p_lim.add_argument("--dir", dest="direction", default="+-", choices=["+-", "+", "-"])
    p_lim.add_argument(
        "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
    )
    p_lim.add_argument("-e", "--engine", help="Engine name.")
    p_lim.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # series
    p_ser = sub.add_parser("series", help="Compute a Taylor/Laurent series expansion.")
    p_ser.add_argument("expression")
    p_ser.add_argument("-v", "--variable", help="Variable (default: x).")
    p_ser.add_argument("--at", dest="point", default="0", help="Expansion point (default: 0).")
    p_ser.add_argument("-n", "--order", type=int, default=6, help="Truncation order (default: 6).")
    p_ser.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # evaluate
    p_eval = sub.add_parser("evaluate", aliases=["eval"], help="Evaluate an expression symbolically or numerically.")
    p_eval.add_argument("expression")
    p_eval.add_argument("-p", "--precision", type=int, help="Decimal digits of precision.")
    p_eval.add_argument(
        "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
    )
    p_eval.add_argument("-e", "--engine", help="Engine name.")
    p_eval.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # compare
    p_cmp = sub.add_parser("compare", help="Check whether two expressions are mathematically equivalent.")
    p_cmp.add_argument("left")
    p_cmp.add_argument("right")
    p_cmp.add_argument(
        "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
    )
    p_cmp.add_argument(
        "-t", "--tolerance", type=float, help="Numerical tolerance threshold for approximate equivalence."
    )
    p_cmp.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # verify
    p_ver = sub.add_parser("verify", help="Independently verify an equation root, identity, or JSON result file.")
    p_ver.add_argument("target", help="Equation, 'lhs = rhs' identity, or path to result.json.")
    p_ver.add_argument("-s", "--solutions", help="Comma-separated candidate roots to verify.")
    p_ver.add_argument("-v", "--variable", help="Variable name.")
    p_ver.add_argument(
        "-A", "--assumptions", help="Domain assumptions (e.g. 'x:positive', 'x:real;y:positive', or JSON)."
    )
    p_ver.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # explain
    p_exp = sub.add_parser("explain", help="Produce a step-by-step mathematical explanation.")
    p_exp.add_argument("expression")
    p_exp.add_argument(
        "-o",
        "--operation",
        default="solve",
        choices=["solve", "simplify", "factor", "expand", "differentiate", "integrate", "limit", "evaluate"],
    )
    p_exp.add_argument("-v", "--variable", help="Variable name.")
    p_exp.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # explore
    p_xpl = sub.add_parser("explore", help="Explore zeros, derivatives, parity, series, and samples.")
    p_xpl.add_argument("expression")
    p_xpl.add_argument("-v", "--variable", help="Variable name.")
    p_xpl.add_argument("--samples", type=int, default=7, help="Number of sample points.")
    p_xpl.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # plot
    p_plot = sub.add_parser("plot", help="Sample a function over a range and optionally save a plot.")
    p_plot.add_argument("expression")
    p_plot.add_argument("-v", "--variable", help="Variable name (default: x).")
    p_plot.add_argument("-r", "--range", default="-10:10", help="Domain as min:max (default: -10:10).")
    p_plot.add_argument("--points", type=int, default=101, help="Number of grid points.")
    p_plot.add_argument("-o", "--output", help="Optional output image path (.png/.svg).")
    p_plot.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # prove
    p_prove = sub.add_parser("prove", help="Check a formal proof via Lean 4 or symbolic identity check.")
    p_prove.add_argument("statement", help="Path to .lean file or theorem statement.")
    p_prove.add_argument("--proof", default="", help="Optional Lean 4 proof body.")
    p_prove.add_argument("-e", "--engine", default="lean", help="Engine (lean or sympy).")
    p_prove.add_argument("--canonical", dest="canonical_statement", help="Canonical mathematical problem statement for anti-drift audit.")
    p_prove.add_argument("--hypotheses", dest="declared_hypotheses", help="Declared hypotheses/assumptions (comma-separated or JSON).")
    p_prove.add_argument("--alignment", dest="spec_alignment", help="Specification alignment status (e.g. congruent, scoped_forced_variant).")
    p_prove.add_argument("--timeout", type=int, help="Timeout in seconds for proof verification (default: 30).")
    p_prove.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # matrix
    p_mat = sub.add_parser("matrix", help="Linear algebra operations (eigen, det, trace, inv, rref, lu, solve).")
    p_mat.add_argument("matrix", help="Matrix literal, e.g. '[[1, 2], [3, 4]]'.")
    p_mat.add_argument(
        "--op",
        default="eigen",
        choices=["eigen", "det", "trace", "inv", "rref", "lu", "solve"],
        help="Matrix operation (default: eigen).",
    )
    p_mat.add_argument("--rhs", help="Right-hand side vector/matrix for --op solve.")
    p_mat.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # ode
    p_ode = sub.add_parser("ode", help="Solve an ordinary differential equation and verify by substitution.")
    p_ode.add_argument("equation", help="ODE expression, e.g. 'diff(y(x), x) + 2*y(x) = exp(x)'.")
    p_ode.add_argument("-f", "--function", default="y", help="Unknown function name (default: y).")
    p_ode.add_argument("-v", "--variable", default="x", help="Independent variable (default: x).")
    p_ode.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # number-theory
    p_nt = sub.add_parser(
        "number-theory",
        aliases=["nt"],
        help="Verified number theory & combinatorics (factorint, isprime, extgcd, crt, totient, binomial, divisors, primefactors, nextprime, factors_perm_check).",
    )
    p_nt.add_argument(
        "operation",
        choices=["factorint", "isprime", "extgcd", "crt", "totient", "binomial", "divisors", "primefactors", "nextprime", "factors_perm_check"],
    )
    p_nt.add_argument("-n", type=int, help="Integer parameter n.")
    p_nt.add_argument("-a", type=int, help="Integer parameter a (for extgcd).")
    p_nt.add_argument("-b", type=int, help="Integer parameter b (for extgcd).")
    p_nt.add_argument("-k", type=int, help="Integer parameter k (for binomial).")
    p_nt.add_argument("--remainders", help="Comma-separated remainders for crt.")
    p_nt.add_argument("--moduli", help="Comma-separated moduli for crt.")
    p_nt.add_argument("--factors1", help="Comma-separated factors list for factors_perm_check.")
    p_nt.add_argument("--factors2", help="Comma-separated factors list for factors_perm_check.")
    p_nt.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # optimize
    p_opt = sub.add_parser("optimize", help="Find and verify minima or maxima of an expression.")
    p_opt.add_argument("expression")
    p_opt.add_argument("-v", "--variable", help="Decision variable (default: x).")
    p_opt.add_argument("-m", "--mode", default="minimize", choices=["minimize", "maximize"])
    p_opt.add_argument("--from", dest="lower", help="Optional interval lower bound.")
    p_opt.add_argument("--to", dest="upper", help="Optional interval upper bound.")
    p_opt.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # stats
    p_st = sub.add_parser("stats", aliases=["statistics"], help="Exact summary statistics with moment verification.")
    p_st.add_argument("data", help="Comma-separated numbers or list literal.")
    p_st.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # tensor
    p_ten = sub.add_parser(
        "tensor",
        help="Differential geometry & tensor calculus (metric inverse, Christoffel, Riemann, Ricci, Einstein).",
    )
    p_ten.add_argument(
        "metric",
        help="Metric matrix literal (e.g. '[[1, 0], [0, r^2]]') or preset ('polar', 'sphere', 'cylindrical', 'minkowski', 'schwarzschild').",
    )
    p_ten.add_argument(
        "-c",
        "--coords",
        help="Comma-separated coordinate symbols (e.g. 'r,theta' or 't,r,theta,phi').",
    )
    p_ten.add_argument(
        "--op",
        default="all",
        choices=["all", "christoffel", "riemann", "ricci", "scalar", "einstein", "metric"],
        help="Tensor computation target (default: all).",
    )
    p_ten.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # search-mathlib
    p_sml = sub.add_parser(
        "search-mathlib",
        aliases=["mathlib"],
        help="Search Lean 4 / Mathlib4 theorems, signatures, and tactic hints.",
    )
    p_sml.add_argument("query", help="Theorem name, concept, or signature pattern.")
    p_sml.add_argument("-n", "--max-results", type=int, default=8, help="Max results (default: 8).")
    p_sml.add_argument("--online", action="store_true", help="Also query the live Loogle Mathlib4 API.")
    p_sml.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # sat-solve (Z3)
    p_sat = sub.add_parser(
        "sat-solve",
        help="Check SAT/SMT satisfiability using Z3 (fail-closed on unknown/unavailable).",
    )
    p_sat.add_argument("expression", help="SMT-LIB formula or logical expression.")
    p_sat.add_argument(
        "--mode",
        default="sat_solve",
        choices=["sat_solve", "smt_check", "logic_verify"],
        help="Z3 operation mode.",
    )
    p_sat.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # literature / zbmath (arXiv:2106.04664)
    p_lit = sub.add_parser(
        "literature",
        aliases=["zbmath", "lit"],
        help="Search peer-reviewed mathematical literature via zbMATH Open (arXiv:2106.04664).",
    )
    p_lit.add_argument("query", help="Search query (e.g. 'riemann hypothesis', 'fermat little theorem').")
    p_lit.add_argument("-n", "--max-results", type=int, default=8, help="Max results (default: 8).")
    p_lit.add_argument("--source", choices=["zbmath", "arxiv", "both"], default="zbmath", help="Literature source backend.")
    p_lit.add_argument("--offline", action="store_true", help="Force offline/fail-closed mode (no live API calls).")
    p_lit.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # msc (Mathematics Subject Classification)
    p_msc = sub.add_parser(
        "msc",
        help="Lookup Mathematics Subject Classification (MSC 2020) codes and hierarchies.",
    )
    p_msc.add_argument("code_or_query", help="MSC code or topic (e.g. '11-XX', '11M06', 'Navier-Stokes').")
    p_msc.add_argument("-n", "--max-results", type=int, default=5, help="Max results (default: 5).")
    p_msc.add_argument("--offline", action="store_true", help="Force offline curated MSC catalog search only.")
    p_msc.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # software (swMATH)
    p_sw = sub.add_parser(
        "software",
        aliases=["swmath"],
        help="Search mathematical research software tracked via swMATH and zbMATH Open.",
    )
    p_sw.add_argument("query", help="Software name or mathematical domain (e.g. 'lean', 'sympy', 'pari').")
    p_sw.add_argument("-n", "--max-results", type=int, default=5, help="Max results (default: 5).")
    p_sw.add_argument("--offline", action="store_true", help="Force offline curated software catalog search only.")
    p_sw.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # verify-citation
    p_vc = sub.add_parser(
        "verify-citation",
        aliases=["citation"],
        help="Audit a mathematical citation against zbMATH Open to eliminate hallucinated references.",
    )
    p_vc.add_argument("citation", help="Citation string, DOI, arXiv ID, or paper title.")
    p_vc.add_argument("--offline", action="store_true", help="Force offline curated catalog validation only.")
    p_vc.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # session
    p_sess = sub.add_parser(
        "session",
        help="Manage reproducible research sessions and conjecture snapshots (show, record, hypothesis, export, clear).",
    )
    p_sess.add_argument(
        "action",
        nargs="?",
        default="show",
        choices=["show", "record", "hypothesis", "export", "clear", "new", "status"],
    )
    p_sess.add_argument("--name", default="default", help="Session name (default: default).")
    p_sess.add_argument("--title", help="Title for new session.")
    p_sess.add_argument("--step", type=int, help="Step index for recorded step.")
    p_sess.add_argument("--command", dest="session_command", help="Command to run and record.")
    p_sess.add_argument("--file", help="File to verify or solve and record into session.")
    p_sess.add_argument("--depends-on", help="Antecedent step index or comma-separated indices.")
    p_sess.add_argument("-e", "--expression", help="Expression to record when action=record.")
    p_sess.add_argument("-o", "--operation", default="solve", help="Operation for action=record (default: solve).")
    p_sess.add_argument("--hypothesis", help="Conjecture statement for action=hypothesis.")
    p_sess.add_argument("--note", default="", help="Optional note for recorded step.")
    p_sess.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # Mathematical Investigation Layer (v0.3.0)
    p_inv = sub.add_parser(
        "investigate",
        help="Create a persistent mathematical investigation dossier for a target claim.",
    )
    p_inv.add_argument("statement", help="The target claim to investigate.")
    p_inv.add_argument("--id", dest="investigation_id", help="Explicit dossier id.")
    p_inv.add_argument("--root", default=".axiom/investigations", help="Dossier root directory.")
    p_inv.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    p_aclaim = sub.add_parser(
        "analyze-claim",
        help="Decompose a claim into variables, hypotheses and boundary conditions.",
    )
    p_aclaim.add_argument("investigation_id", help="Dossier id.")
    p_aclaim.add_argument("--statement", help="Override the claim to analyse.")
    p_aclaim.add_argument("--root", default=".axiom/investigations")
    p_aclaim.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    p_trace = sub.add_parser(
        "trace-dependencies",
        help="Build and audit the proof dependency graph of an investigation.",
    )
    p_trace.add_argument("investigation_id", help="Dossier id.")
    p_trace.add_argument("--lemma", action="append", default=[], help="Lemma statement (repeatable).")
    p_trace.add_argument("--mode", default="identity", choices=["identity", "equation"])
    p_trace.add_argument("--root", default=".axiom/investigations")
    p_trace.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    p_ce = sub.add_parser(
        "find-counterexample",
        help="Actively hunt a counterexample to the target claim.",
    )
    p_ce.add_argument("investigation_id", help="Dossier id.")
    p_ce.add_argument("--statement", help="Override the claim to attack.")
    p_ce.add_argument("--mode", default="identity", choices=["identity", "equation"])
    p_ce.add_argument("--root", default=".axiom/investigations")
    p_ce.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    p_cproofs = sub.add_parser(
        "compare-proofs",
        help="Compare proof routes and surface the hypotheses each one requires.",
    )
    p_cproofs.add_argument("investigation_id", help="Dossier id.")
    p_cproofs.add_argument("--statement", action="append", default=[], help="Proof attempt (repeatable).")
    p_cproofs.add_argument("--mode", default="identity", choices=["identity", "equation"])
    p_cproofs.add_argument("--root", default=".axiom/investigations")
    p_cproofs.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    p_unk = sub.add_parser(
        "list-unknowns",
        help="The Unknown Ledger of an investigation.",
    )
    p_unk.add_argument("investigation_id", help="Dossier id.")
    p_unk.add_argument("--root", default=".axiom/investigations")
    p_unk.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    p_bundle = sub.add_parser(
        "get-evidence-bundle",
        help="Export the immutable provenance package of an investigation.",
    )
    p_bundle.add_argument("investigation_id", help="Dossier id.")
    p_bundle.add_argument("--root", default=".axiom/investigations")
    p_bundle.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    p_export = sub.add_parser(
        "export-investigation",
        help="Render the reproducible dossier report (REPORT.md).",
    )
    p_export.add_argument("investigation_id", help="Dossier id.")
    p_export.add_argument("--root", default=".axiom/investigations")
    p_export.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # engines
    p_eng = sub.add_parser("engines", help="List registered mathematical engines and capabilities.")
    p_eng.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # doctor
    p_doc = sub.add_parser("doctor", help="Run environment, engine, and verification diagnostics.")
    p_doc.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # setup
    p_set = sub.add_parser("setup", help="Register AXIOM MCP server with AI coding agents (Claude, Cursor, Gemini, Codex).")
    p_set.add_argument(
        "-c",
        "--client",
        default="all",
        help="Comma-separated client names (claude-code,cursor,gemini,codex or all).",
    )
    p_set.add_argument(
        "--apply",
        action="store_true",
        help="Write changes to client config files (with automatic .axiom.bak backup).",
    )
    p_set.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    # mcp
    sub.add_parser("mcp", help="Start the AXIOM MCP server over stdio.")

    # desktop-bridge (Tauri sidecar JSON-RPC)
    sub.add_parser("desktop-bridge", help="Start AXIOM desktop JSON-RPC bridge over stdio.")

    seen: set[int] = set()
    for sp_item in sub.choices.values():
        if id(sp_item) not in seen:
            seen.add(id(sp_item))
            sp_item.add_argument("--plain", action="store_true", default=argparse.SUPPRESS)

    return parser


def execute_cli_args(ax: Axiom, args: argparse.Namespace) -> MathResult:
    """Execute a parsed CLI command namespace against an Axiom instance."""
    cmd = args.command
    assump = getattr(args, "assumptions", None)
    if cmd == "parse":
        return ax.parse(args.expression, assumptions=assump)
    elif cmd == "solve":
        return ax.solve(
            args.expression, variable=args.variable, assumptions=assump, engine=args.engine
        )
    elif cmd == "simplify":
        return ax.simplify(args.expression, assumptions=assump, engine=args.engine)
    elif cmd == "factor":
        return ax.factor(args.expression, assumptions=assump, engine=args.engine)
    elif cmd == "expand":
        return ax.expand(args.expression, assumptions=assump, engine=args.engine)
    elif cmd in ("differentiate", "diff"):
        return ax.differentiate(
            args.expression,
            variable=args.variable,
            order=args.order,
            assumptions=assump,
            engine=args.engine,
        )
    elif cmd == "integrate":
        return ax.integrate(
            args.expression,
            variable=args.variable,
            lower=args.lower,
            upper=args.upper,
            assumptions=assump,
            engine=args.engine,
        )
    elif cmd == "limit":
        return ax.limit(
            args.expression,
            variable=args.variable,
            point=args.point,
            direction=args.direction,
            assumptions=assump,
            engine=args.engine,
        )
    elif cmd == "series":
        return ax.series(
            args.expression,
            variable=args.variable,
            point=args.point,
            order=args.order,
        )
    elif cmd in ("evaluate", "eval"):
        return ax.evaluate(
            args.expression,
            precision=args.precision,
            assumptions=assump,
            engine=args.engine,
        )
    elif cmd == "compare":
        return ax.compare(
            args.left,
            args.right,
            assumptions=assump,
            tolerance=getattr(args, "tolerance", None),
        )
    elif cmd == "verify":
        return ax.verify(
            args.target,
            candidate=args.solutions,
            variable=args.variable,
            assumptions=assump,
        )
    elif cmd == "explain":
        return ax.explain(
            args.expression,
            operation=args.operation,
            variable=args.variable,
        )
    elif cmd == "explore":
        return ax.explore(
            args.expression,
            variable=args.variable,
            samples=args.samples,
        )
    elif cmd == "plot":
        try:
            r_min, r_max = _parse_range(args.range)
        except ValueError as exc:
            return error_result("plot", args.expression, str(exc), engine="axiom")
        return ax.plot(
            args.expression,
            variable=args.variable,
            range_=(r_min, r_max),
            points=args.points,
            output=args.output,
        )
    elif cmd == "prove":
        hyps = None
        if getattr(args, "declared_hypotheses", None):
            try:
                hyps = json.loads(args.declared_hypotheses)
            except Exception:
                hyps = [h.strip() for h in args.declared_hypotheses.split(",") if h.strip()]
        return ax.prove(
            args.statement,
            proof=args.proof,
            engine=args.engine,
            canonical_statement=getattr(args, "canonical_statement", None),
            declared_hypotheses=hyps,
            spec_alignment=getattr(args, "spec_alignment", None),
            timeout=getattr(args, "timeout", None),
        )
    elif cmd == "investigate":
        return ax.investigate(
            args.statement,
            investigation_id=args.investigation_id,
            root=args.root,
        )
    elif cmd == "analyze-claim":
        return ax.analyze_claim(
            args.investigation_id,
            root=args.root,
            statement=args.statement,
        )
    elif cmd == "trace-dependencies":
        return ax.trace_dependencies(
            args.investigation_id,
            list(args.lemma),
            root=args.root,
            mode=args.mode,
        )
    elif cmd == "find-counterexample":
        return ax.find_counterexample(
            args.investigation_id,
            root=args.root,
            statement=args.statement,
            mode=args.mode,
        )
    elif cmd == "compare-proofs":
        return ax.compare_proofs(
            args.investigation_id,
            list(args.statement),
            root=args.root,
            mode=args.mode,
        )
    elif cmd == "list-unknowns":
        return ax.list_unknowns(args.investigation_id, root=args.root)
    elif cmd == "get-evidence-bundle":
        return ax.get_evidence_bundle(args.investigation_id, root=args.root)
    elif cmd == "export-investigation":
        return ax.export_investigation(args.investigation_id, root=args.root)
    elif cmd == "matrix":
        return ax.matrix(args.matrix, operation=args.op, rhs=args.rhs)
    elif cmd == "ode":
        return ax.ode(args.equation, function=args.function, variable=args.variable)
    elif cmd in ("number-theory", "nt"):
        rems = (
            [int(x.strip()) for x in args.remainders.split(",") if x.strip()]
            if getattr(args, "remainders", None)
            else None
        )
        mods = (
            [int(x.strip()) for x in args.moduli.split(",") if x.strip()]
            if getattr(args, "moduli", None)
            else None
        )
        f1 = (
            [int(x.strip()) for x in args.factors1.split(",") if x.strip()]
            if getattr(args, "factors1", None)
            else None
        )
        f2 = (
            [int(x.strip()) for x in args.factors2.split(",") if x.strip()]
            if getattr(args, "factors2", None)
            else None
        )
        return ax.number_theory(
            args.operation,
            n=args.n,
            a=args.a,
            b=args.b,
            k=args.k,
            remainders=rems,
            moduli=mods,
            factors1=f1,
            factors2=f2,
        )
    elif cmd == "optimize":
        return ax.optimize(
            args.expression,
            variable=args.variable,
            mode=args.mode,
            lower=args.lower,
            upper=args.upper,
        )
    elif cmd in ("stats", "statistics"):
        return ax.statistics(args.data)
    elif cmd == "tensor":
        return ax.tensor(args.metric, coordinates=args.coords, operation=args.op)
    elif cmd in ("search-mathlib", "mathlib"):
        return ax.search_mathlib(args.query, max_results=args.max_results, online=args.online)
    elif cmd == "sat-solve":
        return ax.sat_solve(args.expression, mode=getattr(args, "mode", "sat_solve"))
    elif cmd == "orchestrate":
        agents = [a.strip() for a in str(getattr(args, "agents", "") or "").split(",") if a.strip()] or None
        return ax.orchestrate(
            args.problem,
            agents=agents,
            root=getattr(args, "root", ".axiom/orchestrator"),
            run_id=getattr(args, "run_id", None),
        )
    elif cmd == "ledger-query":
        return ax.ledger_query(
            statement=getattr(args, "statement", None),
            guarantee=getattr(args, "guarantee", None),
            limit=getattr(args, "limit", 50),
            db_path=getattr(args, "db_path", ".axiom/knowledge.db"),
        )
    elif cmd == "knowledge-query":
        return ax.knowledge_query(
            lemma_id=getattr(args, "lemma_id", None),
            statement=getattr(args, "statement", None),
            guarantee=getattr(args, "guarantee", None),
            detect_cycles=bool(getattr(args, "detect_cycles", False)),
            db_path=getattr(args, "db_path", ".axiom/knowledge.db"),
        )
    elif cmd in ("literature", "zbmath", "lit"):
        return ax.search_literature(
            args.query,
            max_results=args.max_results,
            online=not getattr(args, "offline", False),
            source=getattr(args, "source", "zbmath"),
        )
    elif cmd == "msc":
        return ax.lookup_msc(args.code_or_query, max_results=args.max_results, online=not getattr(args, "offline", False))
    elif cmd in ("software", "swmath"):
        return ax.search_software(args.query, max_results=args.max_results, online=not getattr(args, "offline", False))
    elif cmd in ("verify-citation", "citation"):
        return ax.verify_citation(args.citation, online=not getattr(args, "offline", False))
    elif cmd == "session":
        deps = None
        if getattr(args, "depends_on", None):
            deps = [int(x.strip()) for x in str(args.depends_on).split(",") if x.strip()]
        return ax.session(
            args.action,
            name=args.name,
            title=getattr(args, "title", None),
            step=getattr(args, "step", None),
            command=getattr(args, "session_command", None),
            file=getattr(args, "file", None),
            depends_on=deps,
            expression=args.expression,
            operation=args.operation,
            hypothesis=args.hypothesis,
            note=args.note,
        )
    else:
        return error_result("cli", str(cmd), f"unrecognized or unsupported CLI command '{cmd}'", engine="axiom-cli")


def execute_command(ax: Axiom, tokens: Sequence[str]) -> MathResult:
    """Parse and execute CLI tokens, returning the resulting MathResult."""
    toks = list(tokens)
    if toks and toks[0] in ("axiom", "math"):
        toks = toks[1:]
    if not toks:
        return error_result("cli", "", "empty command line tokens", engine="axiom-cli")
    parser = build_parser(exit_on_error=False)
    try:
        args = parser.parse_args(toks)
    except Exception as exc:
        return error_result(
            "cli", " ".join(tokens), f"invalid command line arguments: {exc}", engine="axiom-cli"
        )
    return execute_cli_args(ax, args)


def main(argv: Sequence[str] | None = None) -> int:
    if sys.platform == "win32":
        try:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            if hasattr(sys.stderr, "reconfigure"):
                sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "mcp":
        return run_stdio_server()

    if args.command == "desktop-bridge":
        from axiom.interfaces.desktop_bridge import DesktopBridge

        DesktopBridge().run_stdio()
        return 0

    ax = Axiom()

    if args.command == "engines":
        infos = [
            {
                "name": info.name,
                "version": info.version,
                "capabilities": list(info.capabilities),
            }
            for info in ax.registry.list_engines()
        ]
        if getattr(args, "json", False):
            print(json.dumps({"engines": infos}, indent=2))
        else:
            for item in infos:
                caps = ", ".join(item["capabilities"])
                print(f"{item['name']} (v{item['version']}): {caps}")
        return 0

    if args.command == "doctor":
        report = run_doctor(ax)
        if getattr(args, "json", False):
            print(json.dumps(report, indent=2))
        else:
            print(f"AXIOM Doctor — status: {'OK' if report['ok'] else 'FAILED'}")
            print(f"  Python:     {report['python']}")
            print(f"  MCP tools:  {report['mcp_tools_count']}")
            print("  Packages:")
            for k, v in report["packages"].items():
                print(f"    - {k:<12} {v or 'not installed'}")
            if "external_toolchains" in report:
                print("  Toolchains:")
                versions = report.get("toolchain_versions", {})
                for k, v in report["external_toolchains"].items():
                    ver_suffix = f" ({versions[k]})" if versions.get(k) else ""
                    print(f"    - {k:<12} {v or 'not installed'}{ver_suffix}")
            if "skills_count" in report and report["skills_count"] > 0:
                print(f"  Agent skills: {report['skills_count']} installed")
                for s in report.get("skills", [])[:6]:
                    print(f"    - {s['name']:<30} ({s['path']})")
                if len(report.get("skills", [])) > 6:
                    print(f"    ... and {len(report['skills']) - 6} more (see skills/README.md)")
            print("  Self-tests:")
            for k, passed in report["self_tests"].items():
                print(f"    - {k:<26} {'PASSED' if passed else 'FAILED'}")
        return 0 if report["ok"] else 1

    if args.command == "setup":
        client_list = [c.strip() for c in args.client.split(",") if c.strip()]
        report = configure_clients(clients=client_list, apply=args.apply)
        if getattr(args, "json", False):
            print(json.dumps(report, indent=2))
        else:
            mode_label = "APPLIED" if args.apply else "DRY-RUN (pass --apply to write)"
            print(f"AXIOM Agent Setup [{mode_label}]")
            for item in report["clients"]:
                print(f"  - {item['client']}: {item['status']} ({item.get('config_path', '')})")
        return 0

    res = execute_cli_args(ax, args)

    if getattr(args, "json", False):
        _safe_print(res.to_json(indent=2))
    elif args.command == "session" and getattr(args, "action", "") == "status":
        _safe_print(res.value_str)
    elif getattr(args, "plain", False):
        _safe_print(res.render())
    else:
        _safe_print(render_box(res))

    return 0 if res.ok else 1


def _safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        safe_text = text.encode(enc, errors="replace").decode(enc, errors="replace")
        print(safe_text)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
