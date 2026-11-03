import { afterEach, describe, expect, it } from "vitest";
import { decodeToolResult } from "./axiom";
import { isVerifiedClaim, type MathResult } from "./contract";
import { _setSourceAccessSupport, parseExactJson, quoteUnsafeIntegers } from "./exactJson";
import { buildArguments, operationById } from "./operations";

const BIG = "9007199254740993"; // 2^53 + 1 — collapses to 2^53 under binary float

describe("parseExactJson (exact integer integrity)", () => {
  afterEach(() => _setSourceAccessSupport(null));

  for (const mode of [true, false]) {
    it(`keeps integers above 2^53 exact (sourceAccess=${mode})`, () => {
      _setSourceAccessSupport(mode);
      const v = parseExactJson<{ n: unknown; m: unknown; s: string; f: number; k: number }>(
        `{"n": ${BIG}, "m": -${BIG}, "s": "x ${BIG} y", "f": 1.5e3, "k": 42}`,
      );
      expect(v.n).toBe(BIG);
      expect(v.m).toBe(`-${BIG}`);
      expect(v.s).toBe(`x ${BIG} y`);
      expect(v.f).toBe(1500);
      expect(v.k).toBe(42);
    });
  }

  it("does not touch digits inside strings with escapes", () => {
    const text = `{"a": "quote \\" ${BIG}", "b": ${BIG}}`;
    expect(quoteUnsafeIntegers(text)).toBe(`{"a": "quote \\" ${BIG}", "b": "${BIG}"}`);
  });
});

describe("buildArguments", () => {
  it("sends unsafe integers as exact decimal strings", () => {
    const r = buildArguments(operationById("number_theory"), { operation: "factorint", n: BIG });
    expect(r).toEqual({ ok: true, args: { operation: "factorint", n: BIG } });
  });

  it("sends safe integers as numbers", () => {
    const r = buildArguments(operationById("number_theory"), { n: "360" });
    expect(r).toEqual({ ok: true, args: { operation: "factorint", n: 360 } });
  });

  it("rejects missing required fields and non-integers", () => {
    expect(buildArguments(operationById("solve"), { expression: "  " }).ok).toBe(false);
    expect(buildArguments(operationById("number_theory"), { n: "3.5" }).ok).toBe(false);
  });

  it("omits empty optional fields", () => {
    const r = buildArguments(operationById("integrate"), { expression: "x", variable: "", lower: "0" });
    expect(r).toEqual({ ok: true, args: { expression: "x", lower: "0" } });
  });
});

describe("isVerifiedClaim (fail-closed display)", () => {
  const base: MathResult = { kind: "solve", input: "x=1", ok: true, guarantee: "verified-substitution" };

  it("requires a passing verification for mathematical guarantees", () => {
    expect(isVerifiedClaim(base)).toBe(false);
    expect(isVerifiedClaim({ ...base, verification: { kind: "k", passed: false } })).toBe(false);
    expect(isVerifiedClaim({ ...base, verification: { kind: "k", passed: true } })).toBe(true);
  });

  it("never treats heuristic, operational or unknown guarantees as verified", () => {
    for (const g of ["heuristic", "unverified", "structural-parse", "made-up-level"]) {
      expect(isVerifiedClaim({ ...base, guarantee: g, verification: { kind: "k", passed: true } })).toBe(false);
    }
  });

  it("never treats a failed computation as verified", () => {
    expect(isVerifiedClaim({ ...base, ok: false, verification: { kind: "k", passed: true } })).toBe(false);
  });
});

describe("decodeToolResult", () => {
  it("returns structuredContent with exact integers", () => {
    const raw = `{"content":[],"structuredContent":{"kind":"number_theory","input":"n","ok":true,"value":{"${BIG}":1},"value_str":"${BIG}","guarantee":"verified-substitution","verification":{"kind":"k","passed":true,"data":{"n":${BIG}}}},"isError":false}`;
    const r = decodeToolResult("math_number_theory", raw);
    expect(r.verification?.data?.n).toBe(BIG);
    expect(isVerifiedClaim(r)).toBe(true);
  });

  it("maps server exceptions to an unverified error result", () => {
    const raw = JSON.stringify({ content: [{ type: "text", text: '{"ok": false, "error": "boom"}' }], isError: true });
    const r = decodeToolResult("math_solve", raw);
    expect(r).toMatchObject({ ok: false, guarantee: "unverified", error: "boom", kind: "solve" });
  });
});
