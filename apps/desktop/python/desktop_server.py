#!/usr/bin/env python3
"""AXIOM Desktop Server — 100% Python puro."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import zipfile
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse, parse_qs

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
SESSIONS_DIR = DATA_HOME / "sessions"
WORKSPACES_DIR = DATA_HOME / "workspaces"

# Sessões ativas em memória (cache; persistidas em disco)
_ACTIVE_SESSIONS: dict[str, dict[str, Any]] = {}


def configure_data_home(path: str | Path | None = None) -> Path:
    """Configure/reconfigure data home (useful for tests)."""
    global DATA_HOME, SESSIONS_DIR, WORKSPACES_DIR, _ACTIVE_SESSIONS
    DATA_HOME = Path(path) if path else Path(os.environ.get("AXIOM_DESKTOP_HOME", Path.home() / ".axiom" / "desktop"))
    SESSIONS_DIR = DATA_HOME / "sessions"
    WORKSPACES_DIR = DATA_HOME / "workspaces"
    for d in (DATA_HOME, SESSIONS_DIR, WORKSPACES_DIR):
        d.mkdir(parents=True, exist_ok=True)
    _ACTIVE_SESSIONS = {}
    return DATA_HOME


configure_data_home()


def _session_path(session_id: str) -> Path:
    safe = "".join(c for c in session_id if c.isalnum() or c in ("-", "_")) or "default"
    return SESSIONS_DIR / f"{safe}.json"


def _workspace_dir(session_id: str) -> Path:
    safe = "".join(c for c in session_id if c.isalnum() or c in ("-", "_")) or "default"
    d = WORKSPACES_DIR / safe
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load_session(session_id: str) -> dict[str, Any] | None:
    if session_id in _ACTIVE_SESSIONS:
        return _ACTIVE_SESSIONS[session_id]
    p = _session_path(session_id)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                _ACTIVE_SESSIONS[session_id] = data
                return data
        except Exception:
            return None
    return None


def _save_session(session: dict[str, Any]) -> None:
    sid = str(session.get("id") or "default")
    _ACTIVE_SESSIONS[sid] = session
    p = _session_path(sid)
    p.write_text(json.dumps(session, indent=2, ensure_ascii=False), encoding="utf-8")


def _list_sessions() -> list[str]:
    ids = set(_ACTIVE_SESSIONS.keys())
    for p in SESSIONS_DIR.glob("*.json"):
        ids.add(p.stem)
    return sorted(ids)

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

    def _send_file(self, status: int, path: Path, content_type: str, download_name: str | None = None) -> None:
        try:
            body = path.read_bytes()
        except FileNotFoundError:
            self._send_json(404, {"error": "not found", "path": str(path)})
            return
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, status: int, body: bytes, content_type: str, download_name: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if download_name:
            self.send_header("Content-Disposition", f'attachment; filename="{download_name}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length) if length > 0 else b""

    # -------- rotas --------

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # API
        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "axiom-desktop", "version": "0.4.0"})
            return
        if path == "/api/engines":
            self._send_json(200, {"engines": list(_ENGINES_REGISTRY.values())})
            return
        if path == "/api/sessions":
            self._send_json(200, {"sessions": _list_sessions()})
            return
        if path.startswith("/api/sessions/") and path.endswith("/workspace"):
            sid = path[len("/api/sessions/"):-len("/workspace")]
            sess = _load_session(sid) or {"id": sid, "steps": [], "weakest_link": "unverified"}
            ws = _workspace_dir(sid)
            latex = ""
            chat = []
            tex = ws / "document.tex"
            chat_path = ws / "chat.json"
            if tex.exists():
                latex = tex.read_text(encoding="utf-8")
            if chat_path.exists():
                try:
                    chat = json.loads(chat_path.read_text(encoding="utf-8"))
                except Exception:
                    chat = []
            self._send_json(200, {"session": sess, "latex": latex, "chat": chat, "workspace": str(ws)})
            return
        if path.startswith("/api/sessions/") and path.endswith("/export"):
            sid = path[len("/api/sessions/"):-len("/export")]
            sess = _load_session(sid) or {"id": sid}
            ws = _workspace_dir(sid)
            latex = (ws / "document.tex").read_text(encoding="utf-8") if (ws / "document.tex").exists() else ""
            chat = []
            if (ws / "chat.json").exists():
                try:
                    chat = json.loads((ws / "chat.json").read_text(encoding="utf-8"))
                except Exception:
                    chat = []
            export = {
                "session": sess,
                "latex": latex,
                "chat": chat,
                "exported_at": __import__("datetime").datetime.now().isoformat(),
                "format": "axiom-workspace-export-v1",
                "workspace": {
                    "has_pdf": (ws / "document.pdf").exists(),
                    "has_compile_log": (ws / "compile.log").exists(),
                },
            }
            fmt = (query.get("format", ["json"])[0] or "json").lower()
            if fmt == "json":
                self._send_json(200, export)
                return
            if fmt == "tex":
                self._send_bytes(200, latex.encode("utf-8"), "application/x-tex; charset=utf-8", download_name=f"{sid}.tex")
                return
            if fmt == "md":
                md = f"# AXIOM Workspace Export ({sid})\n\n## Session\n```json\n{json.dumps(sess, indent=2, ensure_ascii=False)}\n```\n\n## LaTeX\n```tex\n{latex}\n```\n\n## Chat\n```json\n{json.dumps(chat, indent=2, ensure_ascii=False)}\n```\n"
                self._send_bytes(200, md.encode("utf-8"), "text/markdown; charset=utf-8", download_name=f"{sid}.md")
                return
            if fmt == "zip":
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
                    z.writestr("workspace.json", json.dumps(export, indent=2, ensure_ascii=False))
                    z.writestr("document.tex", latex)
                    z.writestr("chat.json", json.dumps(chat, indent=2, ensure_ascii=False))
                    z.writestr("session.json", json.dumps(sess, indent=2, ensure_ascii=False))
                    pdf = ws / "document.pdf"
                    if pdf.exists():
                        z.writestr("document.pdf", pdf.read_bytes())
                    compile_log = ws / "compile.log"
                    if compile_log.exists():
                        z.writestr("compile.log", compile_log.read_text(encoding="utf-8", errors="replace"))
                self._send_bytes(200, buf.getvalue(), "application/zip", download_name=f"{sid}-workspace.zip")
                return
            self._send_json(400, {"error": "unsupported export format", "supported": ["json", "tex", "md", "zip"]})
            return
        if path.startswith("/api/sessions/"):
            sid = path[len("/api/sessions/"):]
            sess = _load_session(sid)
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

        # API: validar matemática (AXIOM) - NÃO é compilação LaTeX real
        if path == "/api/validate-math":
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            expression = (payload.get("expression") or payload.get("latex") or "").strip()
            session_id = payload.get("session_id", "default")
            if not expression:
                self._send_json(400, {"error": "expression é obrigatória"})
                return
            cmd = ["solve", expression, "--engine", "sympy", "--json"]
            result = run_axiom_cli(cmd)
            result["expression"] = expression
            result["session_id"] = session_id
            result["validation_kind"] = "axiom-math"
            self._send_json(200, result)
            return

        # API: compilar LaTeX real (fail-closed se compilador indisponível)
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

            compiler = shutil.which("latexmk") or shutil.which("pdflatex")
            ws = _workspace_dir(session_id)
            tex_path = ws / "document.tex"
            tex_path.write_text(latex, encoding="utf-8")
            # persist workspace metadata
            meta_path = ws / "meta.json"
            meta = {"session_id": session_id, "latex_path": str(tex_path)}
            if meta_path.exists():
                try:
                    meta.update(json.loads(meta_path.read_text(encoding="utf-8")))
                except Exception:
                    pass
            meta["updated_at"] = __import__("datetime").datetime.now().isoformat()
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

            if not compiler:
                self._send_json(200, {
                    "ok": False,
                    "compiled": False,
                    "available": False,
                    "guarantee": "unverified",
                    "error": "No LaTeX compiler found (latexmk/pdflatex). Install TeX Live/MiKTeX to compile PDFs.",
                    "session_id": session_id,
                    "workspace": str(ws),
                    "tex_path": str(tex_path),
                })
                return

            cmd = [compiler, "-interaction=nonstopmode", "-halt-on-error", tex_path.name]
            if os.path.basename(compiler) == "latexmk":
                cmd = [compiler, "-pdf", "-interaction=nonstopmode", "-halt-on-error", tex_path.name]
            try:
                proc = subprocess.run(cmd, cwd=str(ws), capture_output=True, text=True, timeout=60)
                pdf_path = ws / "document.pdf"
                compiled = proc.returncode == 0 and pdf_path.exists()
                log_path = ws / "compile.log"
                log_path.write_text(((proc.stdout or "") + "\n" + (proc.stderr or ""))[-20000:], encoding="utf-8", errors="replace")
                meta["last_compile"] = {
                    "compiled": compiled,
                    "compiler": os.path.basename(compiler),
                    "returncode": proc.returncode,
                    "pdf_path": str(pdf_path) if pdf_path.exists() else None,
                    "log_path": str(log_path),
                }
                meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
                self._send_json(200, {
                    "ok": compiled,
                    "compiled": compiled,
                    "available": True,
                    "compiler": os.path.basename(compiler),
                    "returncode": proc.returncode,
                    "stdout_tail": (proc.stdout or "")[-2000:],
                    "stderr_tail": (proc.stderr or "")[-2000:],
                    "pdf_path": str(pdf_path) if pdf_path.exists() else None,
                    "tex_path": str(tex_path),
                    "log_path": str(log_path),
                    "session_id": session_id,
                    "guarantee": "unverified",
                })
            except subprocess.TimeoutExpired:
                (ws / "compile.log").write_text("timeout", encoding="utf-8")
                self._send_json(200, {"ok": False, "compiled": False, "available": True, "error": "LaTeX compilation timeout", "session_id": session_id, "guarantee": "unverified", "log_path": str(ws / "compile.log")})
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
            sess = {
                "id": sid,
                "created_at": __import__("datetime").datetime.now().isoformat(),
                "steps": [],
                "weakest_link": "unverified",
            }
            _save_session(sess)
            ws = _workspace_dir(sid)
            (ws / "document.tex").write_text(payload.get("latex", ""), encoding="utf-8")
            (ws / "chat.json").write_text("[]", encoding="utf-8")
            self._send_json(201, {"session_id": sid, "status": "created", "workspace": str(ws)})
            return

        # API: salvar workspace da sessão (LaTeX + chat)
        if path.startswith("/api/sessions/") and path.endswith("/workspace"):
            sid = path[len("/api/sessions/"):-len("/workspace")]
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            sess = _load_session(sid) or {"id": sid, "created_at": __import__("datetime").datetime.now().isoformat(), "steps": [], "weakest_link": "unverified"}
            ws = _workspace_dir(sid)
            if "latex" in payload:
                (ws / "document.tex").write_text(str(payload.get("latex") or ""), encoding="utf-8")
            if "chat" in payload:
                (ws / "chat.json").write_text(json.dumps(payload.get("chat") or [], indent=2, ensure_ascii=False), encoding="utf-8")
            sess["updated_at"] = __import__("datetime").datetime.now().isoformat()
            _save_session(sess)
            self._send_json(200, {"ok": True, "session_id": sid, "workspace": str(ws)})
            return

        # API: executar passo em sessão
        if path.startswith("/api/sessions/") and path.endswith("/steps"):
            sid = path[len("/api/sessions/"):-len("/steps")]
            try:
                payload = json.loads(body) if body else {}
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return
            sess = _load_session(sid)
            if sess is None:
                self._send_json(404, {"error": "session not found", "id": sid})
                return
            step = {
                "index": len(sess.get("steps", [])) + 1,
                "command": payload.get("command", ""),
                "expression": payload.get("expression", ""),
                "result": payload.get("result", ""),
                "guarantee": payload.get("guarantee", "unverified"),
                "verified": payload.get("verified", False),
            }
            sess.setdefault("steps", []).append(step)
            sess["weakest_link"] = step["guarantee"]
            _save_session(sess)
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
