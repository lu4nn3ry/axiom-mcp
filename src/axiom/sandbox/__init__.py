"""Sandbox e isolamento de processos (v0.3.1).

- bwrap.py: Wrapper Bubblewrap para execução isolada do Lean 4 e outros engines externos
"""

from axiom.sandbox.bwrap import BwrapSandbox, SandboxError

__all__ = [
    "BwrapSandbox",
    "SandboxError",
]
