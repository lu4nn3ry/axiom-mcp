"""Literature Agent: busca autônoma em arXiv + zbMATH (P3-02, P3-07).

Consulta catálogos de literatura matemática e retorna referências com
garantia catalog-lookup (não verifica correção matemática).
"""

from __future__ import annotations

from typing import Any


class LiteratureAgent:
    """Busca artigos, referências e teoremas conhecidos via AXIOM real."""

    name = "literature"
    max_guarantee = "catalog-lookup"

    def __init__(self, axiom: Any | None = None) -> None:
        self.axiom = axiom

    def search(
        self,
        query: str,
        source: str = "both",
        *,
        online: bool = True,
        max_results: int = 8,
    ) -> dict[str, Any]:
        """Busca literatura via search_literature (zbMATH / arXiv).

        Fail-closed: resultados são catalog lookups, nunca provas matemáticas.
        """
        if self.axiom is None:
            return {
                "agent": "literature", "query": query,
                "sources": source if source != "both" else ["zbmath", "arxiv"],
                "references": [], "count": 0, "guarantee": "unverified",
                "epistemic_state": "inconclusive", "status": "unavailable",
                "note": "AXIOM bridge not configured",
            }
        res = self.axiom.search_literature(
            query, source=source, online=online, max_results=max_results
        )
        value = res.value if isinstance(res.value, dict) else {}
        refs = value.get("matches") or []
        return {
            "agent": "literature",
            "query": query,
            "sources": source if source != "both" else ["zbmath", "arxiv"],
            "references": refs,
            "count": len(refs),
            "guarantee": (res.guarantee.value if hasattr(res.guarantee, "value") else str(res.guarantee)),
            "epistemic_state": (res.epistemic_state.value if hasattr(res.epistemic_state, "value") else str(res.epistemic_state)),
            "status": "completed" if res.ok else "error",
            "error": str(res.error) if res.error else None,
            "note": "Catalog lookup — does not verify correctness of cited results",
        }

    def verify_citation(self, citation: str, *, online: bool = True) -> dict[str, Any]:
        """Verifica se uma citação resolve para um registro indexado (AXIOM real)."""
        if self.axiom is None:
            return {
                "agent": "literature", "citation": citation,
                "citation_status": "unresolved", "hallucination_suspected": False,
                "guarantee": "unverified", "status": "unavailable",
                "note": "Ausência do catálogo não é evidência de falsidade",
            }
        res = self.axiom.verify_citation(citation, online=online)
        value = res.value if isinstance(res.value, dict) else {}
        status = value.get("citation_status", "unresolved")
        return {
            "agent": "literature",
            "citation": citation,
            "citation_status": status,
            "record": value.get("record"),
            "hallucination_suspected": bool(value.get("hallucination_suspected")),
            "resolution": value.get("resolution"),
            "guarantee": (res.guarantee.value if hasattr(res.guarantee, "value") else str(res.guarantee)),
            "status": "completed" if res.ok else "error",
            "note": "Ausência do catálogo não é evidência de falsidade",
        }
