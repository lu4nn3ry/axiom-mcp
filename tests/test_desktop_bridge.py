import json
import unittest

from axiom.interfaces.desktop_bridge import DesktopBridge


class TestDesktopBridge(unittest.TestCase):
    def test_engine_status_method(self):
        bridge = DesktopBridge()
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "engine/status", "params": {}})
        resp = bridge.handle_line(line)
        self.assertIsNotNone(resp)
        obj = json.loads(resp)
        self.assertEqual(obj.get("id"), 1)
        self.assertIn("result", obj)
        self.assertIn("engines", obj["result"])

    def test_unknown_method_returns_error(self):
        bridge = DesktopBridge()
        resp = bridge.handle_line(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "nope", "params": {}}))
        obj = json.loads(resp)
        self.assertEqual(obj["id"], 2)
        self.assertIn("error", obj)


if __name__ == "__main__":
    unittest.main()
