import unittest

from axiom.contract import Guarantee
from axiom.core import Axiom
from axiom.mcp_server import dispatch_tool


class TestZ3Engine(unittest.TestCase):
    def test_sat_solve_fail_closed_when_unavailable(self):
        ax = Axiom()
        z3 = ax.registry.get("z3")
        res = ax.sat_solve("(declare-const x Int)(assert (> x 0))(check-sat)")
        if not z3.available:
            self.assertEqual(res.guarantee, Guarantee.UNVERIFIED)
            self.assertFalse(res.verified)
            self.assertEqual(res.epistemic_state.value, "inconclusive")
            self.assertIn("Z3 not available", (res.error or "") + " " + (res.verification.detail if res.verification else ""))
        else:
            # If available, result must be decisive or explicitly unknown (fail-closed).
            self.assertIn(res.guarantee, {Guarantee.EXACT_SYMBOLIC, Guarantee.UNVERIFIED})

    def test_mcp_sat_solve_dispatch_shape(self):
        ax = Axiom()
        r = dispatch_tool(
            "math_sat_solve",
            {"expression": "(declare-const x Int)(assert (> x 0))(check-sat)", "mode": "sat_solve"},
            axiom=ax,
        )
        self.assertEqual(r.kind, "sat_solve")
        if not ax.registry.get("z3").available:
            self.assertEqual(r.guarantee, Guarantee.UNVERIFIED)
            self.assertFalse(r.verified)

    def test_cli_sat_solve_registered(self):
        from axiom.cli import build_parser

        parser = build_parser(exit_on_error=False)
        args = parser.parse_args(["sat-solve", "(check-sat)", "--mode", "sat_solve"])
        self.assertEqual(args.command, "sat-solve")
        self.assertEqual(args.mode, "sat_solve")


if __name__ == "__main__":
    unittest.main()
