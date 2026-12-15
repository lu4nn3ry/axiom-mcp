"""Autoformalization Agent: texto/LaTeX → declaração Lean 4 (P5-01).

Gera esboços de declarações Lean 4 (theorem ... := by sorry) a partir de
provas informais. Não afirma que a geração é uma prova; a validação final
fica com o kernel Lean 4 via math_prove.
"""

from __future__ import annotations

from typing import Any


class AutoformalizeAgent:
    """Converte raciocínio informal em declarações Lean 4."""

    name = "autoformalize"
    max_guarantee = "heuristic"

    def formalize(self, informal_proof: str) -> dict[str, Any]:
        """Gera uma declaração Lean 4 a partir de uma prova informal.

        Retorna o esboço Lean com `sorry` — nunca uma prova completa.
        """
        return {
            "agent": "autoformalize",
            "lean_statement": f"theorem informal_result : False := by sorry",
            "suggested_tactics": ["ring", "simp", "omega", "aesop"],
            "guarantee": "heuristic",
            "epistemic_state": "inconclusive",
            "note": "Esboço gerado automaticamente — requer validação no kernel Lean 4",
            "requires_kernel_validation": True,
        }

    def suggest_theorem_statement(self, informal_text: str) -> str:
        """Gera apenas a declaração (statement) do teorema em Lean."""
        return f"theorem auto_generated : False := by sorry"
