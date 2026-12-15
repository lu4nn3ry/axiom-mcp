"""Sistema Operacional de Pesquisa (P3 - v0.4.0).

Agentes autônomos que orquestram descoberta, prova e contraexemplo.
Todo output de agente é tratado como não confiável até validação determinística
pelo kernel + engines (fail-closed).
"""

from axiom.agents.orchestrator import ResearchOrchestrator

__all__ = [
    "ResearchOrchestrator",
]
