"""Registro central de operações de domínio avançado (P4).

Mapeia nomes de operações para funções implementadas em módulos específicos
(number_theory, zeta, complexity, topology, functional).
"""

from __future__ import annotations

from typing import Any

# Registro: {nome_operacao: (modulo, funcao, garantia_maxima)}
DOMAIN_REGISTRY: dict[str, tuple[str, str, str]] = {}


def register_domain_op(
    name: str,
    module: str,
    func: str,
    max_guarantee: str = "heuristic",
) -> None:
    """Registra uma operação de domínio."""
    DOMAIN_REGISTRY[name] = (module, func, max_guarantee)


def run_domain_op(
    name: str,
    *args: Any,
    **kwargs: Any,
) -> dict[str, Any]:
    """Executa uma operação de domínio registrada.

    Retorna um dicionário com o resultado bruto; o caller (MCP/CLI) envolve
    em MathResult via kernel/policy.py.
    """
    if name not in DOMAIN_REGISTRY:
        available = ", ".join(sorted(DOMAIN_REGISTRY)) or "nenhuma"
        raise ValueError(f"Operação de domínio desconhecida: {name} (disponíveis: {available})")

    module_name, func_name, max_guarantee = DOMAIN_REGISTRY[name]
    # Importação lazy para evitar carregar todos os módulos de domínio de uma vez
    module = __import__(f"axiom.domains.{module_name}", fromlist=[func_name])
    func = getattr(module, func_name)
    result = func(*args, **kwargs)
    return {
        "operation": name,
        "module": module_name,
        "max_guarantee": max_guarantee,
        "result": result,
    }
