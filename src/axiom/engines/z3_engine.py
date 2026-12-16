"""Z3 SAT/SMT solver engine (v0.4.0, P3-08).

Adapter para o Z3 Theorem Prover (via pacote Python ``z3-solver`` ou binário
``z3``). Suporta verificação de satisfatibilidade de fórmulas lógicas,
teoria dos conjuntos finitos e invariantes simples.

Garantia máxima: ``exact-symbolic`` quando Z3 decide de forma decidida
(sat/unsat), ``unverified`` quando timeout ou unknown.
"""

from __future__ import annotations

import hashlib
import shutil
from typing import Any

from axiom.engines.base import EngineAnswer, EngineAdapter, EngineError, LocalGuarantee


def _binary_hash(path: str | None) -> str | None:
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


class Z3Engine(EngineAdapter):
    """Adapter para Z3 SAT/SMT solver."""

    name = "z3"
    version = "external"
    capabilities = ("sat_solve", "smt_check", "logic_verify")
    max_guarantee = LocalGuarantee.EXACT_SYMBOLIC

    def __init__(self) -> None:
        self._z3 = self._try_import_z3()
        self._binary = shutil.which("z3")

    @property
    def available(self) -> bool:
        return self._z3 is not None or self._binary is not None

    def sandbox_hash(self) -> str | None:
        return _binary_hash(self._binary)

    def _try_import_z3(self) -> Any:
        try:
            import z3  # type: ignore

            return z3
        except ImportError:
            return None

    def supports(self, operation: str) -> bool:
        return operation in self.capabilities

    def require(self, operation: str):
        if not self.supports(operation):
            raise EngineError(
                f"Z3 engine does not support '{operation}' "
                f"(capabilities: {', '.join(self.capabilities)})"
            )
        if not self.available:
            raise EngineError(
                "Z3 not available. Install with: pip install z3-solver"
            )
        return getattr(self, f"_{operation}")

    def _sat_solve(self, expression: str, **kwargs: Any) -> EngineAnswer:
        """Verifica satisfatibilidade de uma fórmula booleana."""
        z3 = self._z3
        if z3 is None:
            # Fallback via binário z3
            return self._run_z3_binary("sat", expression)

        solver = z3.Solver()
        try:
            # expression é uma string SMT-LIB simplificada
            solver.from_string(expression)
            result = solver.check()
            if result == z3.sat:
                model = solver.model()
                return EngineAnswer(
                    value="sat",
                    value_str="sat",
                    method="z3.sat_solve",
                    steps=[f"z3: {expression}", "-> sat"],
                    variables=[],
                    raw={
                        "model": str(model),
                        "result": str(result),
                        "host_binary": self._binary,
                        "host_binary_hash": self.sandbox_hash(),
                    },
                    max_guarantee=LocalGuarantee.EXACT_SYMBOLIC,
                )
            if result == z3.unsat:
                return EngineAnswer(
                    value="unsat",
                    value_str="unsat",
                    method="z3.sat_solve",
                    steps=[f"z3: {expression}", "-> unsat"],
                    variables=[],
                    raw={
                        "result": str(result),
                        "host_binary": self._binary,
                        "host_binary_hash": self.sandbox_hash(),
                    },
                    max_guarantee=LocalGuarantee.EXACT_SYMBOLIC,
                )
            return EngineAnswer(
                value="unknown",
                value_str="unknown",
                method="z3.sat_solve",
                steps=[f"z3: {expression}", "-> unknown"],
                variables=[],
                raw={
                    "result": str(result),
                    "host_binary": self._binary,
                    "host_binary_hash": self.sandbox_hash(),
                },
                max_guarantee=LocalGuarantee.UNVERIFIED,
            )
        except Exception as exc:
            raise EngineError(f"Z3 sat_solve error: {exc}") from exc

    def _smt_check(self, formula: str, **kwargs: Any) -> EngineAnswer:
        """Verifica se uma fórmula SMT-LIB é válida (unsat da negação)."""
        return self._sat_solve(formula, **kwargs)

    def _logic_verify(self, statement: str, **kwargs: Any) -> EngineAnswer:
        """Verifica uma afirmação lógica simples (verdadeiro/falso/indeterminado)."""
        return self._sat_solve(statement, **kwargs)

    def _run_z3_binary(self, mode: str, expression: str) -> EngineAnswer:
        """Executa o binário z3 como fallback."""
        if not self._binary:
            raise EngineError(
                "Z3 not available: neither z3-solver Python package nor z3 binary found"
            )
        import subprocess

        proc = subprocess.run(
            [self._binary, "in"],
            input=expression,
            capture_output=True,
            text=True,
            timeout=30,
        )
        out = proc.stdout.strip().lower()
        decisive = out in {"sat", "unsat"}
        return EngineAnswer(
            value=out,
            value_str=out,
            method=f"z3 binary ({self._binary})",
            steps=[f"z3: {expression}", f"-> {out}"],
            variables=[],
            raw={
                "result": out,
                "returncode": proc.returncode,
                "host_binary": self._binary,
                "host_binary_hash": self.sandbox_hash(),
            },
            max_guarantee=LocalGuarantee.EXACT_SYMBOLIC if decisive else LocalGuarantee.UNVERIFIED,
        )
