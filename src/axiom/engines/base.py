"""Protocolo unificado de adaptadores de engine matemática.

Todo engine deve herdar de ``EngineAdapter`` e declarar:
- ``name``: identificador curto (ex.: "sympy", "lean", "z3")
- ``version``: versão do motor
- ``capabilities``: tupla de operações suportadas (ex.: ("solve", "simplify"))
- ``max_guarantee``: garantia máxima que este engine pode atribuir

Nenhum engine pode atribuir formal-proof exceto o lean_engine.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class LocalGuarantee(str, Enum):
    """Guarantee levels (lightweight copy, synced with kernel.kernel.types.Guarantee)."""

    FORMAL_PROOF = "formal-proof"
    EXACT_SYMBOLIC = "exact-symbolic"
    VERIFIED_SUBSTITUTION = "verified-substitution"
    NUMERICAL_APPROXIMATION = "numerical-approximation"
    STRUCTURAL_PARSE = "structural-parse"
    CATALOG_LOOKUP = "catalog-lookup"
    SAMPLED_VISUALIZATION = "sampled-visualization"
    HEURISTIC = "heuristic"
    UNVERIFIED = "unverified"

    @property
    def rank(self) -> int:
        return _RANK[self]

    def weakest(self, other: "LocalGuarantee") -> "LocalGuarantee":
        return self if self.rank <= other.rank else other


_RANK: dict[LocalGuarantee, int] = {
    LocalGuarantee.FORMAL_PROOF: 5,
    LocalGuarantee.EXACT_SYMBOLIC: 4,
    LocalGuarantee.VERIFIED_SUBSTITUTION: 3,
    LocalGuarantee.NUMERICAL_APPROXIMATION: 2,
    LocalGuarantee.STRUCTURAL_PARSE: 1,
    LocalGuarantee.CATALOG_LOOKUP: 1,
    LocalGuarantee.SAMPLED_VISUALIZATION: 1,
    LocalGuarantee.HEURISTIC: 0,
    LocalGuarantee.UNVERIFIED: 0,
}


@dataclass
class EngineAnswer:
    """Saída bruta de um engine, antes de ser envolvida em MathResult pelo core."""

    value: Any
    value_str: str
    latex: str | None = None
    method: str = ""
    steps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    variables: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
    max_guarantee: LocalGuarantee = LocalGuarantee.UNVERIFIED


class EngineError(Exception):
    """Um engine não pôde realizar a operação solicitada."""


class EngineAdapter(ABC):
    """Classe base para todos os motores matemáticos do AXIOM."""

    name: str = "engine"
    version: str = "0"
    capabilities: tuple[str, ...] = ()
    max_guarantee: LocalGuarantee = LocalGuarantee.UNVERIFIED

    @property
    def info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "capabilities": list(self.capabilities),
            "max_guarantee": self.max_guarantee.value,
            "available": self.available,
        }

    @property
    def available(self) -> bool:
        """True se o engine está instalado e utilizável neste ambiente."""
        return True

    def supports(self, operation: str) -> bool:
        """True se este engine suporta a operação."""
        return operation in self.capabilities

    def require(self, operation: str):
        """Retorna o método bound para a operação ou levanta EngineError."""
        if not self.supports(operation):
            raise EngineError(
                f"engine '{self.name}' does not support '{operation}' "
                f"(capabilities: {', '.join(self.capabilities) or 'none'})"
            )
        return getattr(self, operation)

    def sandbox_hash(self) -> str | None:
        """SHA-256 do binário host, se aplicável (para rastreamento de proveniência)."""
        return None


# --- Backward-compatible aliases ---
Answer = EngineAnswer
Engine = EngineAdapter


@dataclass(frozen=True)
class EngineInfo:
    name: str
    version: str
    capabilities: tuple[str, ...]


def engine_info_from_adapter(adapter: EngineAdapter) -> EngineInfo:
    return EngineInfo(
        name=adapter.name,
        version=adapter.version,
        capabilities=adapter.capabilities,
    )


__all__ = [
    "EngineAnswer",
    "EngineAdapter",
    "EngineError",
    "EngineInfo",
    "LocalGuarantee",
    "Answer",
    "Engine",
    "engine_info_from_adapter",
]
