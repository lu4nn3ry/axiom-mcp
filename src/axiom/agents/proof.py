"""Proof Agent: decompõe conjecturas em lemas menores (P3-04).

Sugeere decomposições e táticas Lean, mas nunca afirma que a prova está
completa sem validação do kernel Lean 4.
"""

from __future__ import annotations

from typing import Any


class ProofAgent:
    """Decompõe conjecturas em lemas e sugere táticas de prova."""

    name = "proof"
    max_guarantee = "heuristic"

    def decompose(self, conjecture: str) -> dict[str, Any]:
        """Propõe uma decomposição da conjectura em lemas menores."""
        return {
            "agent": "proof",
            "conjecture": conjecture,
            "suggested_lemmas": [
                f"Lema: caso base para {conjecture[:60]}",
                f"Lema: passo indutivo para {conjecture[:60]}",
                f"Lema: verificação de condições de contorno para {conjecture[:60]}",
            ],
            "suggested_tactics": ["ring", "simp", "omega", "aesop", "linarith"],
            "guarantee": "heuristic",
            "epistemic_state": "inconclusive",
            "note": "Decomposição heurística — cada lema requer prova formal",
        }

    def suggest_tactics(self, expression: str) -> list[str]:
        """Sugere táticas Lean com base na estrutura algébrica da expressão."""
        tactics = []
        lower = expression.lower()
        if any(op in lower for op in ["+", "-", "*", "=", "^"]):
            tactics.extend(["ring", "simp"])
        if "forall" in lower or "exists" in lower:
            tactics.append("aesop")
        if any(w in lower for op in ["ge", "le", "<", ">", "<=", ">="] for w in [op]):
            tactics.append("linarith")
        if not tactics:
            tactics = ["simp"]
        return tactics
