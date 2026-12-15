"""Núcleo epistêmico imutável do AXIOM (fail-closed).

Este módulo define os tipos fundamentais que todo cálculo matemático deve
respeitar. Nenhuma lógica de LLM, interface ou agente pode alterar estes
tipos diretamente. A promoção de estados epistêmicos só ocorre via
``kernel/policy.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class Guarantee(str, Enum):
    """Logical strength or epistemic classification of a result, from strongest to weakest."""

    # Mathematical correctness guarantees (require a passing independent Verification)
    FORMAL_PROOF = "formal-proof"
    EXACT_SYMBOLIC = "exact-symbolic"
    VERIFIED_SUBSTITUTION = "verified-substitution"
    NUMERICAL_APPROXIMATION = "numerical-approximation"

    # Operational / non-proof states (parsing, catalog lookup, plotting, heuristics)
    STRUCTURAL_PARSE = "structural-parse"
    CATALOG_LOOKUP = "catalog-lookup"
    SAMPLED_VISUALIZATION = "sampled-visualization"
    HEURISTIC = "heuristic"

    # Unverified, refuted, or failed verification
    UNVERIFIED = "unverified"

    @property
    def rank(self) -> int:
        """Higher is stronger. Useful to compare or downgrade claims."""
        return _GUARANTEE_RANK[self]

    @property
    def is_mathematical_claim(self) -> bool:
        """True only for guarantees representing a verified mathematical calculation or proof."""
        return self in (
            Guarantee.FORMAL_PROOF,
            Guarantee.EXACT_SYMBOLIC,
            Guarantee.VERIFIED_SUBSTITUTION,
            Guarantee.NUMERICAL_APPROXIMATION,
        )

    def at_least(self, other: "Guarantee") -> bool:
        return self.rank >= other.rank

    def weakest(self, other: "Guarantee") -> "Guarantee":
        return self if self.rank <= other.rank else other


class EpistemicState(str, Enum):
    """The four mutually exclusive epistemic states of mathematical reasoning."""

    PROOF = "proof"
    APPROXIMATION = "approximation"
    REFUTATION = "refutation"
    INCONCLUSIVE = "inconclusive"


_GUARANTEE_RANK: dict[Guarantee, int] = {
    Guarantee.FORMAL_PROOF: 5,
    Guarantee.EXACT_SYMBOLIC: 4,
    Guarantee.VERIFIED_SUBSTITUTION: 3,
    Guarantee.NUMERICAL_APPROXIMATION: 2,
    Guarantee.STRUCTURAL_PARSE: 1,
    Guarantee.CATALOG_LOOKUP: 1,
    Guarantee.SAMPLED_VISUALIZATION: 1,
    Guarantee.HEURISTIC: 0,
    Guarantee.UNVERIFIED: 0,
}


@dataclass(frozen=True)
class Evidence:
    """Metadata de como o resultado foi obtido. Nunca carrega uma garantia matemática por si."""

    engine: str
    engine_version: str
    method: str
    steps: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    reproducible_with: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Verification:
    """Resultado de uma verificação independente.

    ``passed=True`` é o único caminho para que um resultado matemático receba
    uma garantia de nível 2 ou superior.
    """

    kind: str
    passed: bool
    detail: str
    checks: int = 1
    max_error: float | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MathResult:
    """Resultado final de uma operação matemática. Imutável por contrato."""

    kind: str
    input: str
    ok: bool
    value: Any
    value_str: str
    latex: str | None = None
    variables: list[str] = field(default_factory=list)
    guarantee: Guarantee = Guarantee.UNVERIFIED
    evidence: Evidence | None = None
    verification: Verification | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def verified(self) -> bool:
        """True apenas quando há uma Verification independente e bem-sucedida."""
        return bool(self.verification and self.verification.passed)

    @property
    def epistemic_state(self) -> EpistemicState:
        """Deriva o estado epistêmico da garantia e verificação."""
        if not self.ok:
            return EpistemicState.INCONCLUSIVE
        if self.guarantee == Guarantee.FORMAL_PROOF and self.verified:
            return EpistemicState.PROOF
        if self.guarantee in (
            Guarantee.EXACT_SYMBOLIC,
            Guarantee.VERIFIED_SUBSTITUTION,
        ) and self.verified:
            return EpistemicState.PROOF
        if self.guarantee == Guarantee.NUMERICAL_APPROXIMATION and self.verified:
            return EpistemicState.APPROXIMATION
        if self.guarantee in (Guarantee.UNVERIFIED, Guarantee.HEURISTIC):
            return EpistemicState.INCONCLUSIVE
        if self.guarantee in (
            Guarantee.STRUCTURAL_PARSE,
            Guarantee.CATALOG_LOOKUP,
            Guarantee.SAMPLED_VISUALIZATION,
        ):
            return EpistemicState.INCONCLUSIVE
        return EpistemicState.INCONCLUSIVE

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "input": self.input,
            "ok": self.ok,
            "value": self.value,
            "value_str": self.value_str,
            "latex": self.latex,
            "variables": self.variables,
            "guarantee": self.guarantee.value,
            "epistemic_state": self.epistemic_state.value,
            "verified": self.verified,
            "evidence": {
                "engine": self.evidence.engine,
                "engine_version": self.evidence.engine_version,
                "method": self.evidence.method,
                "steps": self.evidence.steps,
                "limitations": self.evidence.limitations,
                "reproducible_with": self.evidence.reproducible_with,
                "raw": self.evidence.raw,
            }
            if self.evidence
            else None,
            "verification": {
                "kind": self.verification.kind,
                "passed": self.verification.passed,
                "detail": self.verification.detail,
                "checks": self.verification.checks,
                "max_error": self.verification.max_error,
                "data": self.verification.data,
            }
            if self.verification
            else None,
            "warnings": self.warnings,
        }


@dataclass(frozen=True)
class PolicyDecision:
    """Decisão de política de promoção de garantia."""

    allowed: bool
    required_guarantee: Guarantee
    current_guarantee: Guarantee
    reason: str
