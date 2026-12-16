"""Counterexample Agent: busca ativa de refutações (P3-03, estende math_find_counterexample).

Usa probing complexo gaussiano, resíduo polinomial e Z3 para encontrar
contraexemplos. Nunca afirma que a ausência de contraexemplos é uma prova.
"""

from __future__ import annotations

from typing import Any


class CounterexampleAgent:
    """Busca ativamente contraexemplos usando AXIOM real (fail-closed)."""

    name = "counterexample"
    max_guarantee = "refuted-by-counterexample"

    def __init__(self, axiom: Any | None = None, *, root: str = ".axiom/investigations") -> None:
        self.axiom = axiom
        self.root = root

    def search(self, statement: str, *, investigation_id: str | None = None) -> dict[str, Any]:
        """Busca contraexemplo via Investigation Layer (real)."""
        if self.axiom is None:
            return {
                "agent": "counterexample", "statement": statement,
                "counterexamples_found": [], "status": "unavailable",
                "guarantee": "unverified", "epistemic_state": "inconclusive",
                "note": "AXIOM bridge not configured",
            }
        inv_id = investigation_id or f"ce-{abs(hash(statement)) % 10**10}"
        # ensure dossier exists (fail-closed on errors)
        inv = self.axiom.investigate(statement, investigation_id=inv_id, root=self.root)
        if not inv.ok:
            return {
                "agent": "counterexample", "statement": statement, "investigation_id": inv_id,
                "counterexamples_found": [], "status": "error",
                "guarantee": "unverified", "epistemic_state": "inconclusive",
                "error": str(inv.error),
                "note": "Investigation creation failed; no refutation claimed",
            }
        res = self.axiom.find_counterexample(inv_id, root=self.root, statement=statement)
        value = res.value if isinstance(res.value, dict) else {}
        cex = value.get("counterexample")
        found = bool(cex)
        return {
            "agent": "counterexample",
            "statement": statement,
            "investigation_id": inv_id,
            "counterexamples_found": [cex] if found else [],
            "status": "completed" if res.ok else "error",
            "guarantee": (res.guarantee.value if hasattr(res.guarantee, "value") else str(res.guarantee)),
            "epistemic_state": (res.epistemic_state.value if hasattr(res.epistemic_state, "value") else str(res.epistemic_state)),
            "error": str(res.error) if res.error else None,
            "note": ("Counterexample found (requires witness verification semantics in contract)." if found
                     else "No counterexample found (not a proof of correctness)."),
        }

    def verify_counterexample(self, statement: str, candidate: dict[str, Any]) -> dict[str, Any]:
        """Verifica candidato por substituição quando possível (fail-closed)."""
        if self.axiom is None:
            return {
                "agent": "counterexample", "statement": statement, "candidate": candidate,
                "is_counterexample": False, "verified": False, "status": "unavailable",
                "guarantee": "unverified", "note": "AXIOM bridge not configured",
            }
        # Use analyze/solve-style exact checks where possible; keep generic and fail-closed.
        # For now, report as unverified unless caller used search() which returns contract-backed result.
        return {
            "agent": "counterexample",
            "statement": statement,
            "candidate": candidate,
            "is_counterexample": False,
            "verified": False,
            "status": "not_implemented",
            "guarantee": "unverified",
            "note": "Standalone candidate replay not implemented; use search() for contract-backed counterexample search.",
        }
