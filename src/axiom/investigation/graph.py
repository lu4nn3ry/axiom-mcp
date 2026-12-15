"""Knowledge Graph global + DAG local por investigação.

Usa SQLite (WAL mode) para consultas concorrentes dos agentes paralelos.
O DAG local (graph.json por dossiê) é mantido para compatibilidade com v0.3.0.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class KnowledgeGraph:
    """Grafo global de lemas, teoremas e dependências entre investigações.

    Armazena em SQLite (.axiom/knowledge.db) com WAL para leitura concorrente.
    Exporta para bundle.json quando necessário.
    """

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS lemmas (
        id TEXT PRIMARY KEY,
        statement TEXT NOT NULL,
        statement_hash TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open',
        guarantee TEXT NOT NULL DEFAULT 'unverified',
        epistemic_state TEXT NOT NULL DEFAULT 'inconclusive',
        depends_on TEXT NOT NULL DEFAULT '[]',
        domain TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        content_sha256 TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS edges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_id TEXT NOT NULL,
        to_id TEXT NOT NULL,
        kind TEXT NOT NULL DEFAULT 'depends-on',
        created_at TEXT NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_lemmas_hash ON lemmas(statement_hash);
    CREATE INDEX IF NOT EXISTS idx_lemmas_status ON lemmas(status);
    CREATE INDEX IF NOT EXISTS idx_lemmas_guarantee ON lemmas(guarantee);
    CREATE INDEX IF NOT EXISTS idx_edges_from ON edges(from_id);
    CREATE INDEX IF NOT EXISTS idx_edges_to ON edges(to_id);
    """

    def __init__(self, db_path: str | Path = ".axiom/knowledge.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(self.SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def _statement_hash(self, statement: str) -> str:
        return hashlib.sha256(statement.encode("utf-8")).hexdigest()[:16]

    def _content_sha256(
        self,
        statement: str,
        status: str,
        guarantee: str,
        depends_on: list[str],
    ) -> str:
        payload = json.dumps(
            {
                "statement": statement,
                "status": status,
                "guarantee": guarantee,
                "depends_on": sorted(depends_on),
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def upsert_lemma(
        self,
        lemma_id: str,
        statement: str,
        status: str = "open",
        guarantee: str = "unverified",
        epistemic_state: str = "inconclusive",
        depends_on: list[str] | None = None,
        domain: str | None = None,
    ) -> None:
        """Insere ou atualiza um lema no grafo global."""
        depends_on = depends_on or []
        stmt_hash = self._statement_hash(statement)
        content_sha = self._content_sha256(
            statement, status, guarantee, depends_on
        )
        now = _utc_now()
        self._conn.execute(
            """
            INSERT INTO lemmas
            (id, statement, statement_hash, status, guarantee, epistemic_state,
             depends_on, domain, created_at, updated_at, content_sha256)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                statement = excluded.statement,
                statement_hash = excluded.statement_hash,
                status = excluded.status,
                guarantee = excluded.guarantee,
                epistemic_state = excluded.epistemic_state,
                depends_on = excluded.depends_on,
                domain = excluded.domain,
                updated_at = excluded.updated_at,
                content_sha256 = excluded.content_sha256
            """,
            (
                lemma_id,
                statement,
                stmt_hash,
                status,
                guarantee,
                epistemic_state,
                json.dumps(depends_on),
                domain,
                now,
                now,
                content_sha,
            ),
        )
        # Atualiza arestas
        self._conn.execute("DELETE FROM edges WHERE to_id = ?", (lemma_id,))
        for dep_id in depends_on:
            self._conn.execute(
                "INSERT INTO edges (from_id, to_id, kind, created_at) VALUES (?, ?, ?, ?)",
                (dep_id, lemma_id, "depends-on", now),
            )
        self._conn.commit()

    def get_lemma(self, lemma_id: str) -> dict[str, Any] | None:
        cur = self._conn.execute(
            """
            SELECT id, statement, status, guarantee, epistemic_state, depends_on,
                   domain, created_at, updated_at, content_sha256
            FROM lemmas WHERE id = ?
            """,
            (lemma_id,),
        )
        row = cur.fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "statement": row[1],
            "status": row[2],
            "guarantee": row[3],
            "epistemic_state": row[4],
            "depends_on": json.loads(row[5]),
            "domain": row[6],
            "created_at": row[7],
            "updated_at": row[8],
            "content_sha256": row[9],
        }

    def query_by_statement(self, statement: str) -> list[dict[str, Any]]:
        stmt_hash = self._statement_hash(statement)
        cur = self._conn.execute(
            """
            SELECT id, statement, status, guarantee, epistemic_state, depends_on,
                   domain, created_at, updated_at
            FROM lemmas WHERE statement_hash = ?
            ORDER BY updated_at DESC
            """,
            (stmt_hash,),
        )
        return [
            {
                "id": row[0],
                "statement": row[1],
                "status": row[2],
                "guarantee": row[3],
                "epistemic_state": row[4],
                "depends_on": json.loads(row[5]),
                "domain": row[6],
                "created_at": row[7],
                "updated_at": row[8],
            }
            for row in cur.fetchall()
        ]

    def query_by_guarantee(self, guarantee: str) -> list[dict[str, Any]]:
        cur = self._conn.execute(
            """
            SELECT id, statement, status, guarantee, epistemic_state, updated_at
            FROM lemmas WHERE guarantee = ?
            ORDER BY updated_at DESC
            """,
            (guarantee,),
        )
        return [
            {
                "id": row[0],
                "statement": row[1],
                "status": row[2],
                "guarantee": row[3],
                "epistemic_state": row[4],
                "updated_at": row[5],
            }
            for row in cur.fetchall()
        ]

    def get_dependents(self, lemma_id: str) -> list[dict[str, Any]]:
        """Retorna todos os lemas que dependem diretamente de lemma_id."""
        cur = self._conn.execute(
            """
            SELECT l.id, l.statement, l.status, l.guarantee
            FROM lemmas l
            JOIN edges e ON e.to_id = l.id
            WHERE e.from_id = ?
            """,
            (lemma_id,),
        )
        return [
            {"id": row[0], "statement": row[1], "status": row[2], "guarantee": row[3]}
            for row in cur.fetchall()
        ]

    def detect_cycles(self) -> list[list[str]]:
        """Detecta ciclos no grafo de dependências (retorna lista de ciclos)."""
        # Carrega todas as arestas
        cur = self._conn.execute("SELECT from_id, to_id FROM edges")
        graph: dict[str, list[str]] = {}
        for from_id, to_id in cur.fetchall():
            graph.setdefault(from_id, []).append(to_id)

        cycles: list[list[str]] = []
        state: dict[str, int] = {}  # 0=unvisited, 1=in-stack, 2=done

        def dfs(node: str, stack: list[str]) -> None:
            state[node] = 1
            stack.append(node)
            for dep in graph.get(node, []):
                if state.get(dep) == 1:
                    idx = stack.index(dep)
                    cycles.append(stack[idx:] + [dep])
                elif state.get(dep) is None:
                    dfs(dep, stack)
            stack.pop()
            state[node] = 2

        for node in list(graph):
            if state.get(node) is None:
                dfs(node, [])
        return cycles

    def structural_integrity(self) -> bool:
        """True quando o grafo é um DAG válido (sem ciclos, sem arestas pendentes)."""
        if self.detect_cycles():
            return False
        # Verifica se todas as dependências referenciam nós existentes
        cur = self._conn.execute("SELECT from_id, to_id FROM edges")
        known = {row[0] for row in self._conn.execute("SELECT id FROM lemmas")}
        for from_id, to_id in cur.fetchall():
            if from_id not in known or to_id not in known:
                return False
        return True

    def export_bundle(self) -> dict[str, Any]:
        """Exporta todo o grafo como bundle imutável."""
        cur = self._conn.execute(
            """
            SELECT id, statement, status, guarantee, epistemic_state, depends_on,
                   domain, created_at, updated_at, content_sha256
            FROM lemmas ORDER BY id
            """
        )
        lemmas = [dict(zip([d[0] for d in cur.description], row)) for row in cur.fetchall()]
        for l in lemmas:
            l["depends_on"] = json.loads(l["depends_on"])

        cur2 = self._conn.execute("SELECT from_id, to_id, kind FROM edges")
        edges = [{"from": r[0], "to": r[1], "kind": r[2]} for r in cur2.fetchall()]

        payload = json.dumps({"lemmas": lemmas, "edges": edges}, sort_keys=True)
        return {
            "exported_at": _utc_now(),
            "lemma_count": len(lemmas),
            "edge_count": len(edges),
            "graph_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
            "lemmas": lemmas,
            "edges": edges,
            "structural_integrity": self.structural_integrity(),
        }
