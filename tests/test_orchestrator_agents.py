import unittest
from tempfile import TemporaryDirectory

from axiom.agents.counterexample import CounterexampleAgent
from axiom.agents.literature import LiteratureAgent
from axiom.agents.orchestrator import ResearchOrchestrator
from axiom.agents.proof import ProofAgent
from axiom.core import Axiom


class TestAgentsAndOrchestrator(unittest.TestCase):
    def test_literature_agent_uses_real_axiom_search(self):
        ax = Axiom()
        agent = LiteratureAgent(axiom=ax)
        res = agent.search("cook 1971", source="zbmath", online=False, max_results=3)
        self.assertEqual(res["agent"], "literature")
        self.assertEqual(res["status"], "completed")
        self.assertGreater(res["count"], 0)
        self.assertEqual(res["guarantee"], "catalog-lookup")
        self.assertTrue(any("Cook" in str(m.get("authors")) for m in res["references"]))

    def test_counterexample_agent_real_search_no_false_refutation(self):
        ax = Axiom()
        with TemporaryDirectory() as td:
            agent = CounterexampleAgent(axiom=ax, root=td)
            res = agent.search("x + 0 = x", investigation_id="ce-add-zero")
        self.assertEqual(res["status"], "completed")
        self.assertEqual(res["counterexamples_found"], [])
        # No counterexample found must not be promoted to proven.
        self.assertIn(res["guarantee"], ("unverified", "heuristic"))
        self.assertIn(res["epistemic_state"], ("inconclusive", "candidate"))

    def test_proof_agent_decompose_is_heuristic_but_backed_by_analysis(self):
        ax = Axiom()
        with TemporaryDirectory() as td:
            agent = ProofAgent(axiom=ax, root=td)
            res = agent.decompose("x + 0 = x", investigation_id="proof-add-zero")
        self.assertEqual(res["status"], "completed")
        self.assertEqual(res["guarantee"], "heuristic")
        self.assertEqual(res["epistemic_state"], "inconclusive")
        self.assertTrue(res["suggested_lemmas"])
        self.assertIn("analysis", res)

    def test_orchestrator_runs_real_agents_fail_closed(self):
        ax = Axiom()
        with TemporaryDirectory() as td:
            orch = ResearchOrchestrator(root=td, axiom=ax)
            try:
                run = orch.orchestrate(
                    "x + 0 = x",
                    agents=["discovery", "proof", "counterexample", "literature"],
                    run_id="run-test-1",
                )
            finally:
                orch.close()
            self.assertEqual(run["run_id"], "run-test-1")
            self.assertIn("proof", run["results"])
            self.assertIn("counterexample", run["results"])
            self.assertIn("literature", run["results"])
            # weakest-link must remain non-proven for this heuristic flow
            self.assertIn(run["weakest_link"], ("heuristic", "catalog-lookup", "unverified"))
            lit = run["results"]["literature"]
            # literature agent called with online=False in orchestrator; should fail-closed cleanly
            self.assertEqual(lit["agent"], "literature")
            self.assertIn(lit["status"], ("completed", "error"))


if __name__ == "__main__":
    unittest.main()
