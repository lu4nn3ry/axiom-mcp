"""Proof Ledger imutável: histórico de validações com hashes, versões e timestamps.

Cada entrada registra uma validação determinística de um teorema/lema com
SHA-256 do conteúdo, engine usada, garantia atribuída e timestamp UTC.
Nunca é apagado ou reescrito: apenas acrescentado (append-only).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from axiom.kernel.types import EpistemicState, Guarantee, MathResult


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProofLedger:
    """Ledger append-only de provas e validações matemáticas.

    Armazena em SQLite (WAL mode) para consultas concorrentes dos agentes
    paralelos e exportação para bundle.json quando necessário.
    """

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS ledger_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        statement_hash TEXT NOT NULL,
        statement TEXT NOT NULL,
        engine TEXT NOT NULL,
        engine_version TEXT NOT NULL,
        guarantee TEXT NOT NULL,
        epistemic_state TEXT NOT NULL,
        verified INTEGER NOT NULL DEFAULT 0,
        timestamp TEXT NOT NULL,
        content_sha256 TEXT NOT NULL,
        verification_data TEXT
    );

    CREATE INDEX IF NOT EXISTS idx_ledger_statement_hash ON ledger_entries(statement_hash);
    CREATE INDEX IF NOT EXISTS idx_ledger_guarantee ON ledger_entries(guarantee);
    CREATE INDEX IF NOT EXISTS idx_ledger_timestamp ON ledger_entries(timestamp);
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
        engine: str,
        guarantee: Guarantee,
        result: MathResult,
    ) -> str:
        payload = json.dumps(
            {
                "statement": statement,
                "engine": engine,
                "guarantee": guarantee.value,
                "value": result.value,
                "value_str": result.value_str,
                "verification": {
                    "kind": result.verification.kind if result.verification else None,
                    "passed": result.verification.passed if result.verification else None,
                    "detail": result.verification.detail if result.verification else None,
                },
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def record(
        self,
        statement: str,
        engine: str,
        engine_version: str,
        result: MathResult,
    ) -> int:
        """Registra uma entrada no ledger. Retorna o ID da linha inserida."""
        stmt_hash = self._statement_hash(statement)
        content_sha = self._content_sha256(statement, engine, result.guarantee, result)
        ver_data = (
            json.dumps(
                {
                    "kind": result.verification.kind,
                    "passed": result.verification.passed,
                    "detail": result.verification.detail,
                    "checks": result.verification.checks,
                    "data": result.verification.data,
                },
                sort_keys=True,
            )
            if result.verification
            else None
        )
        cur = self._conn.execute(
            """
            INSERT INTO ledger_entries
            (statement_hash, statement, engine, engine_version, guarantee,
             epistemic_state, verified, timestamp, content_sha256, verification_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                stmt_hash,
                statement,
                engine,
                engine_version,
                result.guarantee.value,
                result.epistemic_state.value,
                1 if result.verified else 0,
                _utc_now(),
                content_sha,
                ver_data,
            ),
        )
        self._conn.commit()
        return cur.lastrowid or 0

    def query_by_statement(self, statement: str) -> list[dict[str, Any]]:
        stmt_hash = self._statement_hash(statement)
        cur = self._conn.execute(
            """
            SELECT id, statement_hash, statement, engine, engine_version, guarantee,
                   epistemic_state, verified, timestamp, content_sha256
            FROM ledger_entries WHERE statement_hash = ?
            ORDER BY timestamp DESC
            """,
            (stmt_hash,),
        )
        return [dict(zip([d[0] for d in cur.description], row)) for row in cur.fetchall()]

    def query_by_guarantee(self, guarantee: Guarantee) -> list[dict[str, Any]]:
        cur = self._conn.execute(
            """
            SELECT id, statement_hash, statement, engine, guarantee, epistemic_state,
                   verified, timestamp
            FROM ledger_entries WHERE guarantee = ?
            ORDER BY timestamp DESC
            """,
            (guarantee.value,),
        )
        return [dict(zip([d[0] for d in cur.description], row)) for row in cur.fetchall()]

    def latest_by_statement(self, statement: str) -> dict[str, Any] | None:
        entries = self.query_by_statement(statement)
        return entries[0] if entries else None

    def export_bundle(self) -> dict[str, Any]:
        """Exporta todo o ledger como um pacote imutável (bundle)."""
        cur = self._conn.execute(
            """
            SELECT id, statement_hash, statement, engine, engine_version, guarantee,
                   epistemic_state, verified, timestamp, content_sha256, verification_data
            FROM ledger_entries ORDER BY id
            """
        )
        entries = [dict(zip([d[0] for d in cur.description], row)) for row in cur.fetchall()]
        bundle_payload = json.dumps(entries, sort_keys=True)
        return {
            "exported_at": _utc_now(),
            "entry_count": len(entries),
            "bundle_sha256": hashlib.sha256(bundle_payload.encode("utf-8")).hexdigest(),
            "entries": entries,
        }
