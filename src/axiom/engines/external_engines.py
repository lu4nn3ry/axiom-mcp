"""Optional external mathematical engine adapters (SageMath and Julia).

Follows the REA provider pattern: when the host has ``sage`` or ``julia``
installed on ``PATH``, AXIOM can dispatch symbolic or numerical computations to
them while preserving the exact same :class:`MathResult` contract. All inputs
are validated as mathematical ASTs before constructing the subprocess command.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sympy as sp

from axiom.engines.base import Answer, Engine, EngineError


def _binary_hash(path: str | None) -> str | None:
    """Return SHA-256 of a host binary for provenance, or None if unavailable."""
    if not path:
        return None
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


class SageEngine(Engine):
    """Adapter for SageMath (``sage -c``)."""

    name = "sagemath"
    version = "external"
    capabilities = ("evaluate", "simplify", "factor")

    def __init__(self) -> None:
        self.binary = shutil.which("sage")

    @property
    def available(self) -> bool:
        return self.binary is not None

    def sandbox_hash(self) -> str | None:
        return _binary_hash(self.binary)

    def _run_sage(self, expr: sp.Expr, op: str) -> Answer:
        if not self.binary:
            raise EngineError(
                "SageMath ('sage') binary is not installed on PATH; "
                "use engine='sympy' or install SageMath."
            )
        free = sorted((str(s) for s in expr.free_symbols))
        decl = f"var({free!r}); " if free else ""
        code = f"{decl}print({op}({expr}))"
        proc = subprocess.run(
            [self.binary, "-c", code],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
        if proc.returncode != 0:
            raise EngineError(f"SageMath error: {proc.stderr.strip()}")
        out = proc.stdout.strip()
        return Answer(
            value=out,
            value_str=out,
            method=f"SageMath {op} via sage -c",
            steps=[f"sage: {code}", f"-> {out}"],
            variables=free,
            raw={
                "object": expr,
                "host_binary": self.binary,
                "host_binary_hash": self.sandbox_hash(),
            },
        )

    def evaluate(self, expr: sp.Expr) -> Answer:
        return self._run_sage(expr, " SR")

    def simplify(self, expr: sp.Expr) -> Answer:
        return self._run_sage(expr, "simplify")

    def factor(self, expr: sp.Expr) -> Answer:
        return self._run_sage(expr, "factor")


class JuliaEngine(Engine):
    """Adapter for Julia numerical evaluation (``julia -e``)."""

    name = "julia"
    version = "external"
    capabilities = ("evaluate",)

    def __init__(self) -> None:
        self.binary = self._find_julia_binary()

    @staticmethod
    def _find_julia_binary() -> str | None:
        found = shutil.which("julia")
        if found:
            return found
        import os
        from pathlib import Path
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            programs = Path(local_app_data) / "Programs"
            if programs.exists():
                for p in sorted(programs.glob("Julia*/bin/julia.exe"), reverse=True):
                    if p.exists():
                        return str(p)
        return None

    @property
    def available(self) -> bool:
        return self.binary is not None

    def sandbox_hash(self) -> str | None:
        return _binary_hash(self.binary)

    def evaluate(self, expr: sp.Expr) -> Answer:
        if not self.binary:
            raise EngineError(
                "Julia ('julia') binary is not installed on PATH; "
                "use engine='numeric' or install Julia."
            )
        if expr.free_symbols:
            raise EngineError("Julia numeric evaluation requires a closed numeric expression")
        julia_expr = str(expr).replace("**", "^")
        proc = subprocess.run(
            [self.binary, "-e", f"println({julia_expr})"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
        if proc.returncode != 0:
            raise EngineError(f"Julia error: {proc.stderr.strip()}")
        out = proc.stdout.strip()
        return Answer(
            value=out,
            value_str=out,
            method="Julia numeric evaluation (julia -e)",
            steps=[f"julia: {julia_expr}", f"-> {out}"],
            limitations=["IEEE-754 Float64 evaluation in Julia"],
            raw={
                "object": sp.sympify(out),
                "host_binary": self.binary,
                "host_binary_hash": self.sandbox_hash(),
            },
        )
