"""Proof Agent: decompõe conjecturas em lemas menores (P3-04).

Sugeere decomposições e táticas Lean, mas nunca afirma que a prova está
completa sem validação do kernel Lean 4.
"""

from __future__ import annotations

from typing import Any


class ProofAgent:
    """Decompõe conjecturas e registra estrutura de prova via AXIOM (fail-closed)."""

    name = "proof"
    max_guarantee = "heuristic"  # agent outputs are suggestions; only Lean/kernel can produce formal-proof

    def __init__(self, axiom: Any | None = None, *, root: str = ".axiom/investigations") -> None:
        self.axiom = axiom
        self.root = root

    def decompose(self, conjecture: str, *, investigation_id: str | None = None) -> dict[str, Any]:
        """Analisa claim real e produz decomposição marcada como heuristic/candidate structure."""
        if self.axiom is None:
            return {
                "agent": "proof", "conjecture": conjecture, "status": "unavailable",
                "suggested_lemmas": [], "suggested_tactics": self.suggest_tactics(conjecture),
                "guarantee": "unverified", "epistemic_state": "inconclusive",
                "note": "AXIOM bridge not configured",
            }
        inv_id = investigation_id or f"proof-{abs(hash(conjecture)) % 10**10}"
        inv = self.axiom.investigate(conjecture, investigation_id=inv_id, root=self.root)
        if not inv.ok:
            return {
                "agent": "proof", "conjecture": conjecture, "investigation_id": inv_id,
                "status": "error", "suggested_lemmas": [], "suggested_tactics": self.suggest_tactics(conjecture),
                "guarantee": "unverified", "epistemic_state": "inconclusive",
                "error": str(inv.error),
                "note": "Investigation creation failed; no proof claimed",
            }
        analysis = self.axiom.analyze_claim(inv_id, root=self.root, statement=conjecture)
        analysis_value = analysis.value if isinstance(analysis.value, dict) else {}
        # Heuristic lemma suggestions only; explicit label.
        suggested_lemmas = [
            f"Base case / boundary condition: {conjecture[:80]}",
            f"Main implication step: {conjecture[:80]}",
            f"Closure/well-definedness check: {conjecture[:80]}",
        ]
        return {
            "agent": "proof",
            "conjecture": conjecture,
            "investigation_id": inv_id,
            "status": "completed" if analysis.ok else "error",
            "analysis": analysis_value,
            "suggested_lemmas": suggested_lemmas,
            "suggested_tactics": self.suggest_tactics(conjecture),
            "guarantee": "heuristic",
            "epistemic_state": "inconclusive",
            "note": "Decomposition is heuristic. No lemma is proven until Lean/kernel verifies it.",
        }

    def suggest_tactics(self, expression: str) -> list[str]:
        """Sugere táticas Lean com base na estrutura algébrica da expressão."""
        tactics: list[str] = []
        lower = expression.lower()
        if any(op in lower for op in ["+", "-", "*", "=", "^"]):
            tactics.extend(["ring", "simp"])
        if "forall" in lower or "exists" in lower:
            tactics.append("aesop")
        if any(tok in lower for tok in ["<=", ">=", "<", ">", "le", "ge"]):
            tactics.append("linarith")
        if not tactics:
            tactics = ["simp"]
        # dedupe preserving order
        seen = set()
        out = []
        for t in tactics:
            if t not in seen:
                seen.add(t); out.append(t)
        return out
