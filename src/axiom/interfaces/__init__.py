"""Pontos de entrada do AXIOM (zero lógica matemática aqui).

- mcp_server.py: Servidor JSON-RPC 2.0 via stdio expondo as 29+ tools
- cli.py: Comandos axiom / math com lazy imports
- desktop_bridge.py: JSON-RPC persistente para o sidecar do Tauri v2
"""

from axiom.interfaces.desktop_bridge import DesktopBridge

__all__ = [
    "DesktopBridge",
]
