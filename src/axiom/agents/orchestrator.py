"""ResearchOrchestrator: coordena agentes autônomos (P3-01).

Recebe um problema matemático, executa agentes especializados e agrega
resultados com weakest-link. Todos os outputs de agente são tratados como
não confiáveis até validação determinística pelo kernel + engines (fail-closed).
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from axiom.investigation.graph import KnowledgeGraph
from axiom.kernel.types import Guarantee



def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run_id() -> str:
    return f"run-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3)}"


class ResearchOrchestrator:
    """Orquestra a execução de múltiplos agentes sobre um mesmo problema."""

    def __init__(
        self,
        root: str | Path = ".axiom/orchestrator",
        kg: KnowledgeGraph | None = None,
        axiom: Any | None = None,
    ) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.kg = kg or KnowledgeGraph(str(self.root / "knowledge.db"))
        self.axiom = axiom
        self._agents = self._build_agents()

    def close(self) -> None:
        self.kg.close()

    def _build_agents(self) -> dict[str, Any]:
        # Local imports avoid import cycles.
        from axiom.agents.counterexample import CounterexampleAgent
        from axiom.agents.discovery import DiscoveryAgent
        from axiom.agents.literature import LiteratureAgent
        from axiom.agents.proof import ProofAgent

        investigations_root = str(self.root / "investigations")
        return {
            "discovery": DiscoveryAgent(axiom=self.axiom),
            "proof": ProofAgent(axiom=self.axiom, root=investigations_root),
            "counterexample": CounterexampleAgent(axiom=self.axiom, root=investigations_root),
            "literature": LiteratureAgent(axiom=self.axiom),
        }

    def orchestrate(
        self,
        problem: str,
        agents: list[str] | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Executa o problema com os agentes especificados em paralelo.

        Args:
            problem: Enunciado do problema matemático (texto ou LaTeX).
            agents: Lista de agentes a usar (default: ["discovery", "proof", "counterexample"]).
            run_id: ID explícito da execução (gerado se omitido).

        Returns:
            Dicionário com o ID da execução, status e resultados por agente.
        """
        agents = agents or ["discovery", "proof", "counterexample"]
        rid = run_id or _run_id()
        run_dir = self.root / rid
        run_dir.mkdir(parents=True, exist_ok=True)

        results: dict[str, Any] = {}
        errors: dict[str, str] = {}

        # Each agent output is untrusted until validated by kernel/engines.
        for agent_name in agents:
            try:
                result = self._run_agent(agent_name, problem, run_dir)
                results[agent_name] = result
            except Exception as exc:  # noqa: BLE001
                errors[agent_name] = str(exc)
                results[agent_name] = {
                    "status": "error",
                    "error": str(exc),
                    "guarantee": "unverified",
                    "epistemic_state": "inconclusive",
                }

        # Weakest-link da cadeia
        guarantees = [
            r.get("guarantee", "unverified")
            for r in results.values()
            if isinstance(r, dict) and "guarantee" in r
        ]

        weakest = Guarantee.UNVERIFIED
        for g_str in guarantees:
            try:
                g = Guarantee(g_str)
            except ValueError:
                g = Guarantee.UNVERIFIED
            weakest = weakest.weakest(g)

        # Record a claim node in Knowledge Graph (fail-closed status).
        stmt_hash = hashlib.sha256(problem.encode("utf-8")).hexdigest()[:16]
        lemma_id = f"claim-{stmt_hash}"
        proof = results.get("proof") if isinstance(results.get("proof"), dict) else {}
        cex = results.get("counterexample") if isinstance(results.get("counterexample"), dict) else {}
        status = "open"
        if cex.get("counterexamples_found"):
            status = "refuted"
        elif proof.get("status") == "completed":
            status = "candidate"
        self.kg.upsert_lemma(
            lemma_id=lemma_id,
            statement=problem,
            status=status,
            guarantee=weakest.value,
            epistemic_state="inconclusive",
            depends_on=[],
        )

        run_record = {
            "run_id": rid,
            "problem": problem,
            "agents": agents,
            "results": results,
            "errors": errors,
            "weakest_link": weakest.value,
            "created_at": _utc_now(),
            "path": str(run_dir),
        }

        # Persiste o registro da execução
        (run_dir / "run.json").write_text(
            json.dumps(run_record, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )

        return run_record

    def _run_agent(self, agent_name: str, problem: str, run_dir: Path) -> dict[str, Any]:
        """Executa um agente específico e persiste seu resultado."""
        agent = self._agents.get(agent_name)
        if agent is None:
            raise ValueError(f"Agente desconhecido: {agent_name}")

        if agent_name == "discovery":
            result = agent.generate_hypothesis("general", problem)
        elif agent_name == "proof":
            result = agent.decompose(problem, investigation_id=f"proof-{_run_id()}")
        elif agent_name == "counterexample":
            result = agent.search(problem, investigation_id=f"ce-{_run_id()}")
        elif agent_name == "literature":
            result = agent.search(problem, source="both", online=False)
        else:
            raise ValueError(f"Agente desconhecido: {agent_name}")

        (run_dir / f"{agent_name}.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
        return result

    def status(self, run_id: str) -> dict[str, Any] | None:
        """Retorna o status de uma execução anterior."""
        run_dir = self.root / run_id
        run_file = run_dir / "run.json"
        if not run_file.exists():
            return None
        return json.loads(run_file.read_text(encoding="utf-8"))

    def list_runs(self) -> list[str]:
        """Lista todos os IDs de execução."""
        if not self.root.exists():
            return []
        return sorted(
            p.name
            for p in self.root.iterdir()
            if p.is_dir() and (p / "run.json").exists()
        )
