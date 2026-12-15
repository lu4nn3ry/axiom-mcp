#!/usr/bin/env python3
"""AXIOM Desktop Server — 100% Python puro."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Optional

DESKTOP_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = DESKTOP_DIR / "frontend"
STATIC_DIR = DESKTOP_DIR / "static"

DEFAULT_PORT = 8765

_ENGINES_REGISTRY = {
    "sympy": {"name": "sympy", "version": "external", "capabilities": ["solve", "simplify", "differentiate", "integrate"], "max_guarantee": "exact-symbolic", "available": False},
    "numeric": {"name": "numeric", "version": "external", "capabilities": ["evaluate", "nsolve", "nintegrate"], "max_guarantee": "numerical-approximation", "available": False},
    "lean": {"name": "lean", "version": "external", "capabilities": ["prove"], "max_guarantee": "formal-proof", "available": False},
    "z3": {"name": "z3", "version": "external", "capabilities": ["sat_solve", "smt_check"], "max_guarantee": "exact-symbolic", "available": False},
}

# --- Data home para persistência (padrão Kiro Crew) ---
DATA_HOME = Path(os.environ.get("AXIOM_DESKTOP_HOME", Path.home() / ".axiom" / "desktop"))
DATA_HOME.mkdir(parents=True, exist_ok=True)
SESSIONS_DIR = DATA_HOME / "sessions"
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

# Sessões ativas em memória (será substituído por SQLite)
_ACTIVE_SESSIONS: dict[str, dict[str, Any]] = {}

# Contador de requisições para logging
_REQUEST_ID = 0


def _find_axiom_cmd() -> list[str] | None:
    """Localiza o comando axiom (CLI) no PATH ou via python -m."""
    axiom_bin = shutil.which("axiom")
    if axiom_bin:
        return [axiom_bin]
    # Fallback: tentar python -m axiom.cli
    return ["python3", "-m", "axiom.cli"]


def run_axiom_cli(command: list[str], timeout: int = 30) -> dict[str, Any]:
    """Executa o AXIOM CLI via subprocess e retorna o resultado parseado."""
    axiom_cmd = _find_axiom_cmd()
    if axiom_cmd is None:
        return {"error": "axiom CLI não encontrado no PATH", "guarantee": "unverified", "verified": False}

    full_cmd = axiom_cmd + command
    try:
        proc = subprocess.run(
            full_cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(Path.home() / "axiom-mcp"),  # workdir do projeto
        )
        stdout = proc.stdout.strip()
        stderr = proc.stderr.strip()

        # Tentar parsear JSON se o output for JSON (com --json)
        try:
            return json.loads(stdout)
        except (json.JSONDecodeError, ValueError):
            return {
                "raw": stdout,
                "stderr": stderr,
                "returncode": proc.returncode,
                "guarantee": "unverified",
                "verified": proc.returncode == 0,
            }
    except subprocess.TimeoutExpired:
        return {"error": "timeout", "guarantee": "unverified", "verified": False}
    except FileNotFoundError:
        return {"error": "axiom CLI não encontrado", "guarantee": "unverified", "verified": False}
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc), "guarantee": "unverified", "verified": False}


def _next_request_id() -> int:
    global _REQUEST_ID
    _REQUEST_ID += 1
    return _REQUEST_ID


class DesktopRequestHandler(BaseHTTPRequestHandler):
    """Handler HTTP para o AXIOM Desktop.

    Expõe REST API em /api/* e serve arquivos estáticos do frontend.
    """

    server_version = "AXIOM-Desktop/0.4.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        req_id = _next_request_id()
        sys.stderr.write(f"[axiom-desktop #{req_id}] {self.address_string()} - {format % args}\n")

    # -------- helpers --------

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: int, html: str) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, status: int, path: Path, content_type: str) -> None:
        try:
            body = path.read_bytes()
        except FileNotFoundError:
            self._send_json(404, {"error": "not found", "path": str(path)})
            return
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length) if length > 0 else b""

    # -------- rotas --------

    def do_GET(self) -> None:
        path = self.path.split("?")[0]

        # API
        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "axiom-desktop", "version": "0.4.0"})
            return
        if path == "/api/engines":
            self._send_json(200, {"engines": list(_ENGINES_REGISTRY.values())})
            return
        if path == "/api/sessions":
            self._send_json(200, {"sessions": list(_ACTIVE_SESSIONS.keys())})
            return
        if path.startswith("/api/sessions/"):
            sid = path[len("/api/sessions/"):]
            sess = _ACTIVE_SESSIONS.get(sid)
            if sess is None:
                self._send_json(404, {"error": "session not found", "id": sid})
                return
            self._send_json(200, sess)
            return

        # Frontend estático
        if path == "/" or path == "/index.html":
            self._send_file(200, FRONTEND_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            self._send_file(200, STATIC_DIR / rel, "application/octet-stream")
            return
        if path.startswith("/frontend/"):
            rel = path[len("/frontend/"):]
            self._send_file(200, FRONTEND_DIR / rel, "application/octet-stream")
            return

        self._send_json(404, {"error": "not found", "path": path})

    def do_POST(self) -> None:
        path = self.path.split("?")[0]
        body = self._read_body()

        # API: resolver expressão matemática (conectado ao AXIOM real via CLI)
        if path == "/api/solve":
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            expr = payload.get("expression", "")
            engine = payload.get("engine", "sympy")
            session_id = payload.get("session_id", "default")

            if not expr:
                self._send_json(400, {"error": "expression é obrigatória"})
                return

            cmd = ["solve", expr]
            if engine and engine != "sympy":
                cmd += ["--engine", engine]
            cmd += ["--json"]

            result = run_axiom_cli(cmd)
            result["expression"] = expr
            result["engine"] = engine
            result["session_id"] = session_id
            self._send_json(200, result)
            return

        # API: investigação (conectado ao AXIOM real via CLI)
        if path == "/api/investigate":
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            statement = payload.get("statement", "")
            investigation_id = payload.get("investigation_id")

            if not statement:
                self._send_json(400, {"error": "statement é obrigatório"})
                return

            cmd = ["investigate", statement]
            if investigation_id:
                cmd += ["--investigation-id", investigation_id]
            cmd += ["--json"]

            result = run_axiom_cli(cmd)
            result["statement"] = statement
            self._send_json(200, result)
            return

        # API: compilar/validar LaTeX (workspace científico tipo Prism)
        if path == "/api/compile-latex":
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            latex = payload.get("latex", "")
            session_id = payload.get("session_id", "default")

            if not latex.strip():
                self._send_json(400, {"error": "latex é obrigatório"})
                return

            # Envia para o CLI do AXIOM como expressão para validação
            cmd = ["solve", latex, "--engine", "sympy", "--json"]
            result = run_axiom_cli(cmd)
            result["latex"] = latex
            result["session_id"] = session_id
            result["compiled"] = result.get("ok", False)
            self._send_json(200, result)
            return

        # API: ação de assistente IA (sumarizar, revisar, buscar literatura, etc.)
        if path == "/api/ai-action":
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            action = payload.get("action", "")
            latex = payload.get("latex", "")
            prompt = payload.get("prompt", "")
            investigation_id = payload.get("investigation_id")

            if not action:
                self._send_json(400, {"error": "action é obrigatório"})
                return

            full_statement = prompt + "\n\n--- DOCUMENTO LATEX ---\n" + latex
            cmd = ["investigate", full_statement]
            if investigation_id:
                cmd += ["--investigation-id", investigation_id]
            cmd += ["--json"]

            result = run_axiom_cli(cmd)
            result["action"] = action
            result["statement"] = full_statement
            self._send_json(200, result)
            return

        # API: criar sessão
        if path == "/api/sessions":
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            sid = payload.get("session_id") or f"sess-{_next_request_id()}"
            _ACTIVE_SESSIONS[sid] = {
                "id": sid,
                "created_at": __import__("datetime").datetime.now().isoformat(),
                "steps": [],
                "weakest_link": "unverified",
            }
            self._send_json(201, {"session_id": sid, "status": "created"})
            return

        # API: executar passo em sessão
        if path.startswith("/api/sessions/") and path.endswith("/steps"):
            sid = path[len("/api/sessions/"):-len("/steps")]
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            sess = _ACTIVE_SESSIONS.get(sid)
            if sess is None:
                self._send_json(404, {"error": "session not found", "id": sid})
                return
            step = {
                "index": len(sess["steps"]) + 1,
                "command": payload.get("command", ""),
                "expression": payload.get("expression", ""),
                "result": payload.get("result", ""),
                "guarantee": payload.get("guarantee", "unverified"),
                "verified": payload.get("verified", False),
            }
            sess["steps"].append(step)
            # weakest-link
            sess["weakest_link"] = step["guarantee"]
            self._send_json(201, step)
            return

        self._send_json(404, {"error": "not found", "path": path})


class ThreadingHTTPServer(HTTPServer):
    """HTTP server com suporte a threads para requisições concorrentes."""

    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="AXIOM Desktop Server (100% Python)")
    parser.add_argument("--host", default="127.0.0.1", help="Host para bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Porta (default: {DEFAULT_PORT})")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), DesktopRequestHandler)
    print(f"AXIOM Desktop Server rodando em http://{args.host}:{args.port}")
    print(f"Data home: {DATA_HOME}")
    print("Pressione Ctrl+C para parar.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor...")
        server.shutdown()


if __name__ == "__main__":
    main()
