"""ResearchSession: registro de passos matemáticos com weakest-link e memória incremental.

Integra com o Knowledge Graph global para que lemas já provados sejam
reutilizados entre investigações (memória matemática incremental, P3-09).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from axiom.investigation.graph import KnowledgeGraph
from axiom.kernel.types import EpistemicState, Guarantee, MathResult


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Hypothesis:
    """Uma conjectura ou afirmação matemática rastreada durante uma sessão."""

    statement: str
    status: str = "open"  # "open", "verified", "refuted", "plausible"
    guarantee: str = Guarantee.UNVERIFIED.value
    detail: str = ""


@dataclass
class ResearchSession:
    """Sessão de pesquisa persistente ou em memória.

    Cada entrada registra um MathResult com seu índice de passo, garantia e
    dependências. O weakest-link da cadeia é a garantia mais fraca de qualquer
    nó na cadeia de dependências.
    """

    name: str = "default"
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    entries: list[dict[str, Any]] = field(default_factory=list)
    hypotheses: list[Hypothesis] = field(default_factory=list)
    _kg: KnowledgeGraph | None = None

    def __post_init__(self) -> None:
        if self._kg is None:
            self._kg = KnowledgeGraph()

    def close(self) -> None:
        if self._kg is not None:
            self._kg.close()

    def record(
        self,
        result: MathResult,
        *,
        note: str = "",
        depends_on: list[int] | None = None,
        lemma_id: str | None = None,
        statement: str | None = None,
    ) -> int:
        """Append a MathResult to the session and return its step index."""
        idx = len(self.entries) + 1
        item = result.to_dict()
        if note:
            item["note"] = note
        item["step_index"] = idx

        step_valid = bool(result.ok and result.verified)
        step_guar_str = item.get("guarantee", Guarantee.UNVERIFIED.value)
        try:
            step_guar = Guarantee(step_guar_str)
        except ValueError:
            step_guar = Guarantee.UNVERIFIED

        if depends_on is None:
            deps = [idx - 1] if idx > 1 else []
        else:
            deps = [int(d) for d in depends_on if int(d) != idx]

        broken_deps: list[int] = []
        chain_guar = step_guar if step_valid else Guarantee.UNVERIFIED

        for d_idx in deps:
            if d_idx <= 0 or d_idx >= idx or d_idx > len(self.entries):
                broken_deps.append(d_idx)
                continue
            dep_item = self.entries[d_idx - 1]
            try:
                dep_guar = Guarantee(dep_item.get("guarantee", Guarantee.UNVERIFIED.value))
            except ValueError:
                dep_guar = Guarantee.UNVERIFIED
            chain_guar = chain_guar.weakest(dep_guar)
            if not dep_item.get("verified", False):
                broken_deps.append(d_idx)

        chain_valid = step_valid and not broken_deps

        item["step_valid"] = step_valid
        item["chain_valid"] = chain_valid
        item["chain_guarantee"] = chain_guar.value
        item["broken_dependencies"] = broken_deps
        item["lemma_id"] = lemma_id

        # Se há um lema associado, registra no Knowledge Graph global
        if lemma_id and statement and self._kg is not None:
            self._kg.upsert_lemma(
                lemma_id=lemma_id,
                statement=statement,
                status="proven" if step_valid else "open",
                guarantee=step_guar.value,
                epistemic_state=result.epistemic_state.value,
                depends_on=[],
            )

        self.entries.append(item)
        return idx

    def add_hypothesis(self, hypothesis: Hypothesis) -> int:
        """Adiciona uma hipótese à sessão e retorna seu índice."""
        self.hypotheses.append(hypothesis)
        return len(self.hypotheses)

    def weakest_link(self) -> Guarantee:
        """Retorna a garantia mais fraca de todas as entradas da sessão."""
        if not self.entries:
            return Guarantee.UNVERIFIED
        current = Guarantee(self.entries[0].get("guarantee", Guarantee.UNVERIFIED.value))
        for entry in self.entries[1:]:
            try:
                g = Guarantee(entry.get("guarantee", Guarantee.UNVERIFIED.value))
            except ValueError:
                g = Guarantee.UNVERIFIED
            current = current.weakest(g)
        return current

    def chain_valid(self) -> bool:
        """True apenas quando todos os passos são válidos e sem dependências quebradas."""
        return all(
            e.get("step_valid", False) and e.get("chain_valid", False)
            for e in self.entries
        )

    def export_graph_to_kg(self) -> None:
        """Exporta todos os lemas da sessão para o Knowledge Graph global."""
        if self._kg is None:
            return
        for entry in self.entries:
            lid = entry.get("lemma_id")
            stmt = entry.get("input", "")
            if lid and stmt:
                self._kg.upsert_lemma(
                    lemma_id=lid,
                    statement=stmt,
                    status="proven" if entry.get("verified") else "open",
                    guarantee=entry.get("guarantee", Guarantee.UNVERIFIED.value),
                    epistemic_state=entry.get("epistemic_state", "inconclusive"),
                    depends_on=[],
                )

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "created_at": self.created_at,
            "entries": self.entries,
            "hypotheses": [asdict(h) for h in self.hypotheses],
            "weakest_link": self.weakest_link().value,
            "chain_valid": self.chain_valid(),
            "entry_count": len(self.entries),
        }
