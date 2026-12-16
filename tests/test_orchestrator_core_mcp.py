import unittest
from tempfile import TemporaryDirectory

from axiom.core import Axiom
from axiom.mcp_server import dispatch_tool


class TestOrchestratorCoreAndMCP(unittest.TestCase):
    def test_core_orchestrate_fail_closed(self):
        ax = Axiom()
        with TemporaryDirectory() as td:
            res = ax.orchestrate("x + 0 = x", agents=["proof", "counterexample"], root=td, run_id="run-core")
        self.assertTrue(res.ok)
        self.assertEqual(res.kind, "orchestrate")
        self.assertIn(res.guarantee.value, ("heuristic", "unverified", "catalog-lookup"))
        self.assertNotEqual(res.guarantee.value, "formal-proof")
        self.assertEqual(res.value["run_id"], "run-core")

    def test_mcp_orchestrate_and_ledger_knowledge(self):
        ax = Axiom()
        with TemporaryDirectory() as td:
            r = dispatch_tool("math_orchestrate", {"problem": "x + 0 = x", "agents": ["proof"], "root": td, "run_id": "run-mcp"}, axiom=ax)
            self.assertTrue(r.ok)
            self.assertEqual(r.value["run_id"], "run-mcp")

            # create a ledger entry via a real verification result record path? easiest: use ledger directly through API after manual record
            from axiom.kernel.ledger import ProofLedger
            from axiom.contract import MathResult, Guarantee, Verification
            # store db in temp
            db = td + "/k.db"
            ledger = ProofLedger(db_path=db)
            try:
                mr = MathResult(
                    kind="prove", input="x=x", ok=True, value=True, value_str="ok",
                    guarantee=Guarantee.FORMAL_PROOF,
                    verification=Verification(kind="lean-kernel", passed=True, detail="ok"),
                )
                ledger.record("x=x", "lean", "test", mr)
            finally:
                ledger.close()

            lq = dispatch_tool("math_ledger_query", {"statement": "x=x", "db_path": db}, axiom=ax)
            self.assertTrue(lq.ok)
            self.assertEqual(lq.value["count"], 1)

            # knowledge graph query
            from axiom.investigation.graph import KnowledgeGraph
            kg = KnowledgeGraph(db_path=db)
            try:
                kg.upsert_lemma("l1", "x=x", status="proven", guarantee="formal-proof", epistemic_state="proven")
            finally:
                kg.close()
            kq = dispatch_tool("math_knowledge_query", {"lemma_id": "l1", "db_path": db}, axiom=ax)
            self.assertTrue(kq.ok)
            self.assertEqual(kq.value["lemma"]["id"], "l1")


if __name__ == "__main__":
    unittest.main()
