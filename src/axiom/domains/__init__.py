"""Ferramentas de domínio avançado (P4 - v0.4.0).

Cada módulo em ``domains/`` é isolado por área matemática e não depende de LLM.
Todos retornam MathResult com garantia apropriada via kernel/policy.py.
"""

from axiom.domains.core import DOMAIN_REGISTRY, run_domain_op, register_domain_op

# --- Registro de operações de teoria dos números (P4-01) ---
register_domain_op(
    "abc_quality",
    "number_theory",
    "abc_quality",
    max_guarantee="verified-substitution",
)
register_domain_op(
    "beal_counterexample_search",
    "number_theory",
    "beal_counterexample_search",
    max_guarantee="verified-substitution",
)
register_domain_op(
    "schanuel_independence_test",
    "number_theory",
    "schanuel_independence_test",
    max_guarantee="heuristic",
)

__all__ = [
    "DOMAIN_REGISTRY",
    "run_domain_op",
    "register_domain_op",
]
