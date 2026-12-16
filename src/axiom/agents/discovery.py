"""Discovery Agent: gera hipóteses matemáticas (sempre heuristic, P3-03).

Nunca afirma que uma hipótese é verdadeira. Apenas sugere construções
plausíveis para validação posterior pelo kernel + engines.
"""

from __future__ import annotations

from typing import Any


class DiscoveryAgent:
    """Gera hipóteses matemáticas (heuristic only; fail-closed)."""

    name = "discovery"
    max_guarantee = "heuristic"

    def __init__(self, axiom: Any | None = None) -> None:
        self.axiom = axiom

    def generate_hypothesis(self, domain: str, context: str = "") -> dict[str, Any]:
        """Gera hipótese heurística. Nunca marca como provada."""
        statement = f"Hipótese heurística em {domain}: {context[:100]}".strip()
        result: dict[str, Any] = {
            "agent": "discovery",
            "domain": domain,
            "statement": statement,
            "confidence": 0.3,
            "method": "pattern-based",
            "guarantee": "heuristic",
            "epistemic_state": "inconclusive",
            "verified": False,
            "note": "Não é uma prova — requer validação independente",
        }
        # Optional: keep strictly heuristic. No automatic proof claim.
        # (Real decomposition lives in ProofAgent/Investigation layer.)
        return result

    def batch_hypotheses(self, domain: str, count: int = 3, context: str = "") -> list[dict[str, Any]]:
        return [self.generate_hypothesis(domain, context) for _ in range(max(0, int(count)))]
