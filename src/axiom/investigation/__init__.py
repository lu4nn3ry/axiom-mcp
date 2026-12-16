"""Camada de investigação (v0.3.0) + Knowledge Graph global (v0.4.0).

- dossier.py: spec.json, unknowns.json, REPORT.md, bundle SHA-256
- graph.py: DAG local + Knowledge Graph global (SQLite + JSON export)
- session.py: ResearchSession + memória incremental de lemas
"""

import importlib.util
import sys
from pathlib import Path

# Re-exportar funções do módulo original axiom.investigation (arquivo .py).
# O pacote axiom/investigation/ tem prioridade sobre o arquivo axiom/investigation.py,
# então precisamos carregar o arquivo original explicitamente.
_pkg_dir = Path(__file__).resolve().parent
_orig_path = _pkg_dir.parent / "investigation.py"
_orig_mod = None
if _orig_path.exists():
    _spec = importlib.util.spec_from_file_location("axiom.investigation._original", _orig_path)
    _orig_mod = importlib.util.module_from_spec(_spec)
    sys.modules["axiom.investigation._original"] = _orig_mod
    _spec.loader.exec_module(_orig_mod)
    investigate = _orig_mod.investigate
    analyze_claim = _orig_mod.analyze_claim
    trace_dependencies = _orig_mod.trace_dependencies
    find_counterexample = _orig_mod.find_counterexample
    compare_proofs = _orig_mod.compare_proofs
    list_unknowns = _orig_mod.list_unknowns
    get_evidence_bundle = _orig_mod.get_evidence_bundle
    export_investigation = _orig_mod.export_investigation
    Investigation = _orig_mod.Investigation

from axiom.investigation.dossier import InvestigationDossier
from axiom.investigation.graph import KnowledgeGraph
from axiom.investigation.session import ResearchSession

__all__ = [
    "investigate",
    "analyze_claim",
    "trace_dependencies",
    "find_counterexample",
    "compare_proofs",
    "list_unknowns",
    "get_evidence_bundle",
    "export_investigation",
    "Investigation",
    "InvestigationDossier",
    "KnowledgeGraph",
    "ResearchSession",
]
