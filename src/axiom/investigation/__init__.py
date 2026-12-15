"""Camada de investigação (v0.3.0) + Knowledge Graph global (v0.4.0).

- dossier.py: spec.json, unknowns.json, REPORT.md, bundle SHA-256
- graph.py: DAG local + Knowledge Graph global (SQLite + JSON export)
- session.py: ResearchSession + memória incremental de lemas
"""

import importlib.util
import sys
from pathlib import Path

# Re-exportar a função investigate do módulo original axiom.investigation (arquivo .py)
# O pacote axiom/investigation/ tem prioridade sobre o arquivo axiom/investigation.py,
# então precisamos carregar o arquivo original explicitamente.
_pkg_dir = Path(__file__).resolve().parent
_orig_path = _pkg_dir.parent / "investigation.py"
if _orig_path.exists():
    _spec = importlib.util.spec_from_file_location("axiom.investigation._original", _orig_path)
    _orig_mod = importlib.util.module_from_spec(_spec)
    sys.modules["axiom.investigation._original"] = _orig_mod
    _spec.loader.exec_module(_orig_mod)
    investigate = _orig_mod.investigate

from axiom.investigation.dossier import InvestigationDossier
from axiom.investigation.graph import KnowledgeGraph
from axiom.investigation.session import ResearchSession

__all__ = [
    "investigate",
    "InvestigationDossier",
    "KnowledgeGraph",
    "ResearchSession",
]
