"""DesktopBridge: JSON-RPC persistente para o sidecar do Tauri v2 (P5-02).

O Tauri inicia `axiom desktop-bridge` como processo filho persistente.
O frontend React envia chamadas JSON-RPC e recebe eventos de progresso
(streaming de notificações enquanto os agentes rodam em paralelo).

Não há lógica matemática aqui — apenas roteamento de mensagens JSON-RPC
para o servidor MCP existente.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from axiom.mcp_server import dispatch_tool


class DesktopBridge:
    """Bridge JSON-RPC 2.0 para o desktop Tauri v2."""

    def __init__(self) -> None:
        self._buffer = ""

    def handle_line(self, line: str) -> str | None:
        """Processa uma linha JSON-RPC e retorna a resposta JSON (ou None para notificações)."""
        line = line.strip()
        if not line:
            return None
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            return json.dumps({
                "jsonrpc": "2.0",
                "error": {"code": -32700, "message": "Parse error"},
                "id": None,
            })

        method = request.get("method")
        params = request.get("params", {}) or {}
        req_id = request.get("id")

        try:
            if method == "investigation/run":
                result = self._run_investigation(params)
            elif method == "engine/status":
                result = self._engine_status(params)
            elif method == "ledger/query":
                result = self._ledger_query(params)
            elif method == "axiom/tool":
                # Despacha para qualquer tool MCP existente
                tool_name = params.get("tool", "")
                arguments = params.get("arguments", {})
                from axiom.core import Axiom

                ax = Axiom()
                result = dispatch_tool(tool_name, arguments, axiom=ax)
                if hasattr(result, "to_dict"):
                    result = result.to_dict()
            else:
                raise ValueError(f"Método desconhecido: {method}")

            response: dict[str, Any] = {"jsonrpc": "2.0", "result": result}
            if req_id is not None:
                response["id"] = req_id
            return json.dumps(response)

        except Exception as exc:  # noqa: BLE001
            error_response: dict[str, Any] = {
                "jsonrpc": "2.0",
                "error": {"code": -32603, "message": str(exc)},
            }
            if req_id is not None:
                error_response["id"] = req_id
            return json.dumps(error_response)

    def _run_investigation(self, params: dict[str, Any]) -> dict[str, Any]:
        """Executa uma investigação via tool math_investigate."""
        statement = params.get("statement", "")
        investigation_id = params.get("investigation_id")
        from axiom.core import Axiom

        ax = Axiom()
        result = ax.investigate(statement, investigation_id=investigation_id)
        return result.to_dict() if hasattr(result, "to_dict") else result

    def _engine_status(self, params: dict[str, Any]) -> dict[str, Any]:
        """Retorna status de todos os engines registrados."""
        from axiom.registry import EngineRegistry

        registry = EngineRegistry()
        engines = []
        for e in registry.list_engines():
            engines.append(e if isinstance(e, dict) else getattr(e, "info", e))
        return {"engines": engines}

    def _ledger_query(self, params: dict[str, Any]) -> dict[str, Any]:
        """Consulta o Proof Ledger."""
        from axiom.kernel.ledger import ProofLedger

        statement = params.get("statement", "")
        ledger = ProofLedger()
        try:
            entry = ledger.latest_by_statement(statement)
            return {"entry": entry}
        finally:
            ledger.close()

    def run_stdio(self) -> None:
        """Loop principal stdio JSON-RPC (chamado pelo Tauri sidecar)."""
        for line in sys.stdin:
            response = self.handle_line(line)
            if response is not None:
                print(response, flush=True)


def main() -> None:
    bridge = DesktopBridge()
    bridge.run_stdio()


if __name__ == "__main__":
    main()
