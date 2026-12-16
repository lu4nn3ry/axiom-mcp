import importlib.util
import json
import threading
import time
import unittest
from http.server import HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen


def load_desktop_server_module():
    path = Path(__file__).resolve().parents[1] / "apps" / "desktop" / "python" / "desktop_server.py"
    spec = importlib.util.spec_from_file_location("axiom_desktop_server_testmod", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestDesktopServer(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.mod = load_desktop_server_module()
        self.mod.configure_data_home(self.tmp.name)
        self.server = self.mod.ThreadingHTTPServer(("127.0.0.1", 0), self.mod.DesktopRequestHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        time.sleep(0.05)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def _get(self, path):
        with urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def _post(self, path, payload):
        body = json.dumps(payload).encode("utf-8")
        req = Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_health(self):
        status, data = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["service"], "axiom-desktop")

    def test_session_workspace_persist_and_export(self):
        status, created = self._post("/api/sessions", {"latex": "\\section{Hi}"})
        self.assertEqual(status, 201)
        sid = created["session_id"]

        st, listed = self._get("/api/sessions")
        self.assertEqual(st, 200)
        self.assertIn(sid, listed["sessions"])

        st, ws = self._get(f"/api/sessions/{sid}/workspace")
        self.assertEqual(st, 200)
        self.assertIn("\\section{Hi}", ws["latex"])

        st, saved = self._post(f"/api/sessions/{sid}/workspace", {"latex": "x^2 = 4", "chat": [{"role": "user", "content": "hi"}]})
        self.assertEqual(st, 200)
        self.assertTrue(saved["ok"])

        st, ws2 = self._get(f"/api/sessions/{sid}/workspace")
        self.assertEqual(st, 200)
        self.assertEqual(ws2["latex"], "x^2 = 4")
        self.assertEqual(ws2["chat"][0]["content"], "hi")

        st, exported = self._get(f"/api/sessions/{sid}/export")
        self.assertEqual(st, 200)
        self.assertEqual(exported["format"], "axiom-workspace-export-v1")
        self.assertEqual(exported["latex"], "x^2 = 4")

        # export formats (portable local bundle/files)
        with urlopen(f"http://127.0.0.1:{self.port}/api/sessions/{sid}/export?format=md", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            md = resp.read().decode("utf-8")
            self.assertIn("# AXIOM Workspace Export", md)
            self.assertIn("x^2 = 4", md)

        with urlopen(f"http://127.0.0.1:{self.port}/api/sessions/{sid}/export?format=tex", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            tex = resp.read().decode("utf-8")
            self.assertIn("x^2 = 4", tex)

        with urlopen(f"http://127.0.0.1:{self.port}/api/sessions/{sid}/export?format=zip", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            blob = resp.read()
            self.assertTrue(blob.startswith(b"PK"))
            import io, zipfile
            z = zipfile.ZipFile(io.BytesIO(blob))
            names = set(z.namelist())
            self.assertIn("workspace.json", names)
            self.assertIn("document.tex", names)
            self.assertIn("chat.json", names)

    def test_compile_latex_fail_closed_when_no_compiler(self):
        original_which = self.mod.shutil.which
        self.mod.shutil.which = lambda name: None
        try:
            st, res = self._post("/api/compile-latex", {"latex": "\\documentclass{article}\\begin{document}x\\end{document}", "session_id": "s1"})
        finally:
            self.mod.shutil.which = original_which
        self.assertEqual(st, 200)
        self.assertFalse(res["compiled"])
        self.assertFalse(res["available"])
        self.assertIn("No LaTeX compiler", res["error"])

    def test_validate_math_uses_axiom_cli_result(self):
        original = self.mod.run_axiom_cli
        self.mod.run_axiom_cli = lambda cmd, timeout=30: {"ok": True, "verified": True, "guarantee": "verified-substitution", "value": ["2"], "cmd": cmd}
        try:
            st, res = self._post("/api/validate-math", {"expression": "x+1=3", "session_id": "s2"})
        finally:
            self.mod.run_axiom_cli = original
        self.assertEqual(st, 200)
        self.assertEqual(res["validation_kind"], "axiom-math")
        self.assertTrue(res["ok"])
        self.assertEqual(res["session_id"], "s2")


if __name__ == "__main__":
    unittest.main()
