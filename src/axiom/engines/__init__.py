"""Engine registry exports.

Expõe adaptadores de engine (SymPy, Numeric/mpmath, Lean 4, SageMath, Julia, Z3)
com a interface unificada de ``EngineAdapter``.
"""

from axiom.engines.base import (
    Answer,
    Engine,
    EngineError,
    EngineInfo,
    LocalGuarantee,
    engine_info_from_adapter,
)
from axiom.engines.external_engines import JuliaEngine, SageEngine
from axiom.engines.lean_engine import LeanEngine
from axiom.engines.numeric_engine import NumericEngine
from axiom.engines.sympy_engine import SymPyEngine

__all__ = [
    "Answer",
    "Engine",
    "EngineError",
    "EngineInfo",
    "LocalGuarantee",
    "engine_info_from_adapter",
    "JuliaEngine",
    "LeanEngine",
    "NumericEngine",
    "SageEngine",
    "SymPyEngine",
]
