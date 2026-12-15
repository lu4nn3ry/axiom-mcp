"""InvestigationDossier: gerencia spec.json, unknowns.json, REPORT.md, bundle SHA-256.

Cada dossiê é um diretório em .axiom/investigations/<id>/ com artefatos imutáveis.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class InvestigationDossier:
    """Dossiê de investigação persistente em disco."""

    def __init__(self, root: str | Path, investigation_id: str) -> None:
        self.root = Path(root)
        self.investigation_id = investigation_id
        self.dir = self.root / self._safe_name(investigation_id)
        self.evidence_dir = self.dir / "evidence"

    @staticmethod
    def _safe_name(name: str) -> str:
        cleaned = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
        return cleaned.strip("_") or "default"

    @property
    def spec_path(self) -> Path:
        return self.dir / "spec.json"

    @property
    def graph_path(self) -> Path:
        return self.dir / "graph.json"

    @property
    def unknowns_path(self) -> Path:
        return self.dir / "unknowns.json"

    @property
    def bundle_path(self) -> Path:
        return self.dir / "bundle.json"

    @property
    def report_path(self) -> Path:
        return self.dir / "REPORT.md"

    def exists(self) -> bool:
        return self.spec_path.exists()

    def create(
        self,
        statement: str,
        scope: dict[str, Any] | None = None,
        assumptions: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Cria um novo dossiê. Falha se já existir."""
        if self.exists():
            raise FileExistsError(
                f"Dossiê {self.investigation_id} já existe em {self.dir}"
            )

        self.dir.mkdir(parents=True, exist_ok=True)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)

        spec = {
            "investigation_id": self.investigation_id,
            "statement": statement,
            "status": "open",
            "created_at": _utc_now(),
            "scope": scope or {},
            "assumptions": assumptions or {},
        }
        self._write_json(self.spec_path, spec)
        self._write_json(
            self.graph_path,
            {
                "nodes": [],
                "edges": [],
                "dag_structural_integrity": True,
                "logical_implication_proven": False,
                "cycles": [],
            },
        )
        self._write_json(
            self.unknowns_path,
            {
                "unknowns": [],
                "count": 0,
                "updated_at": _utc_now(),
                "blocking": 0,
            },
        )
        return spec

    def write_spec(self, spec: dict[str, Any]) -> None:
        self._write_json(self.spec_path, spec)

    def read_spec(self) -> dict[str, Any]:
        if not self.spec_path.exists():
            return {}
        return self._read_json(self.spec_path)

    def write_graph(self, graph: dict[str, Any]) -> None:
        self._write_json(self.graph_path, graph)

    def read_graph(self) -> dict[str, Any]:
        if not self.graph_path.exists():
            return {"nodes": [], "edges": []}
        return self._read_json(self.graph_path)

    def write_unknowns(self, unknowns: dict[str, Any]) -> None:
        self._write_json(self.unknowns_path, unknowns)

    def read_unknowns(self) -> dict[str, Any]:
        if not self.unknowns_path.exists():
            return {"unknowns": [], "count": 0}
        return self._read_json(self.unknowns_path)

    def write_evidence(self, name: str, payload: Any) -> Path:
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        return self._write_json(self.evidence_dir / f"{self._safe_name(name)}.json", payload)

    def write_report(self, content: str) -> Path:
        self.dir.mkdir(parents=True, exist_ok=True)
        self.report_path.write_text(content, encoding="utf-8")
        return self.report_path

    def write_bundle(self, bundle: dict[str, Any]) -> Path:
        self._write_json(self.bundle_path, bundle)
        return self.bundle_path

    def read_bundle(self) -> dict[str, Any] | None:
        if not self.bundle_path.exists():
            return None
        return self._read_json(self.bundle_path)

    def _write_json(self, path: Path, payload: Any) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, default=str) + "\n",
            encoding="utf-8",
        )
        return path

    def _read_json(self, path: Path) -> Any:
        return json.loads(path.read_text(encoding="utf-8"))

    def compute_bundle_digest(self) -> str:
        """SHA-256 de todos os artefatos do dossiê (exceto bundle.json)."""
        digest = hashlib.sha256()
        if self.dir.exists():
            for path in sorted(self.dir.rglob("*")):
                if path.is_file() and path.name != "bundle.json":
                    with path.open("rb") as f:
                        for chunk in iter(lambda: f.read(65536), b""):
                            digest.update(chunk)
        return digest.hexdigest()
