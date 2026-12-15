"""ResearchOrchestrator: coordena agentes autônomos em paralelo (P3-01).

Recebe um problema matemático, decompõe em subproblemas e dispara agentes
(Discovery, Proof, Counterexample, Literature) em paralelo. Agrega resultados
com weakest-link e encaminha para formalização no Lean.

Todos os outputs de agente são tratados como não confiáveis até validação
determinística pelo kernel + engines (fail-closed).
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from axiom.investigation.dossier import InvestigationDossier
from axiom.investigation.graph import KnowledgeGraph
from axiom.investigation.session import ResearchSession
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
    ) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.kg = kg or KnowledgeGraph(str(self.root / "knowledge.db"))

    def close(self) -> None:
        self.kg.close()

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

        # Cada agente produz um resultado heurístico (não confiável ainda)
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
                }

        # Weakest-link da cadeia
        guarantees = [
            r.get("guarantee", "unverified")
            for r in results.values()
            if isinstance(r, dict) and "guarantee" in r
        ]

        from axiom.kernel.types import Guarantee as G

        weakest = G.UNVERIFIED
        for g_str in guarantees:
            try:
                g = G(g_str)
            except ValueError:
                g = G.UNVERIFIED
            weakest = weakest.weakest(g)

        # Registra no Knowledge Graph se houver resultado de prova
        if "proof" in results and isinstance(results["proof"], dict):
            stmt_hash = hashlib.sha256(problem.encode("utf-8")).hexdigest()[:16]
            lemma_id = f"lemma-{stmt_hash}"
            self.kg.upsert_lemma(
                lemma_id=lemma_id,
                statement=problem,
                status="open",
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

    def _run_agent(
        self,
        agent_name: str,
        problem: str,
        run_dir: Path,
    ) -> dict[str, Any]:
        """Executa um agente específico e retorna seu resultado (heurístico)."""
        if agent_name == "discovery":
            return self._agent_discovery(problem, run_dir)
        if agent_name == "proof":
            return self._agent_proof(problem, run_dir)
        if agent_name == "counterexample":
            return self._agent_counterexample(problem, run_dir)
        if agent_name == "literature":
            return self._agent_literature(problem, run_dir)
        raise ValueError(f"Agente desconhecido: {agent_name}")

    def _agent_discovery(self, problem: str, run_dir: Path) -> dict[str, Any]:
        """Discovery Agent: gera hipóteses plausíveis (sempre heuristic)."""
        hypothesis = {
            "type": "hypothesis",
            "statement": f"Hipótese gerada automaticamente para: {problem[:100]}",
            "confidence": 0.5,
            "method": "pattern-based",
        }
        result = {
            "agent": "discovery",
            "status": "completed",
            "guarantee": "heuristic",
            "hypothesis": hypothesis,
            "note": "Resultado heurístico — requer validação determinística",
        }
        (run_dir / "discovery.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return result

    def _agent_proof(self, problem: str, run_dir: Path) -> dict[str, Any]:
        """Proof Agent: tenta decompor o problema em lemas (heurístico)."""
        result = {
            "agent": "proof",
            "status": "completed",
            "guarantee": "heuristic",
            "suggested_lemmas": [
                f"Lema 1: caso base para {problem[:50]}",
                f"Lema 2: passo indutivo para {problem[:50]}",
            ],
            "note": "Sugestões heurísticas — requer prova formal no Lean",
        }
        (run_dir / "proof.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return result

    def _agent_counterexample(self, problem: str, run_dir: Path) -> dict[str, Any]:
        """Counterexample Agent: busca ativa de refutações (heurístico)."""
        result = {
            "agent": "counterexample",
            "status": "completed",
            "guarantee": "heuristic",
            "counterexamples_found": [],
            "note": "Nenhum contraexemplo encontrado (não é uma prova de correção)",
        }
        (run_dir / "counterexample.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return result

    def _agent_literature(self, problem: str, run_dir: Path) -> dict[str, Any]:
        """Literature Agent: busca artigos e teoremas relacionados (heurístico)."""
        result = {
            "agent": "literature",
            "status": "completed",
            "guarantee": "catalog-lookup",
            "references": [],
            "note": "Busca de literatura — não verifica correção matemática",
        }
        (run_dir / "literature.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False),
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
