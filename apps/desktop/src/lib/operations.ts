/**
 * Calculator operations exposed by the MVP. Each maps form fields onto an
 * existing AXIOM MCP tool (src/axiom/mcp_server.py TOOL_DEFINITIONS) — the
 * desktop adds no mathematics of its own.
 */

export interface FieldSpec {
  key: string;
  label: string;
  placeholder?: string;
  kind?: "text" | "integer" | "select";
  options?: string[];
  optional?: boolean;
  defaultValue?: string;
}

export interface Operation {
  id: string;
  label: string;
  tool: string;
  fields: FieldSpec[];
  example: Record<string, string>;
  /** Fixed arguments merged into every call (e.g. simplify mode). */
  fixed?: Record<string, unknown>;
}

const EXPR = (placeholder: string): FieldSpec => ({ key: "expression", label: "Expression", placeholder });
const VAR: FieldSpec = { key: "variable", label: "Variable", placeholder: "x", optional: true };
const ASSUME: FieldSpec = {
  key: "assumptions",
  label: "Assumptions",
  placeholder: "x:positive",
  optional: true,
};

export const OPERATIONS: Operation[] = [
  {
    id: "solve",
    label: "Solve",
    tool: "math_solve",
    fields: [EXPR("x^2 - 5*x + 6 = 0"), VAR, ASSUME],
    example: { expression: "x^2 - 5*x + 6 = 0" },
  },
  {
    id: "simplify",
    label: "Simplify",
    tool: "math_simplify",
    fields: [
      EXPR("sin(x)^2 + cos(x)^2"),
      { key: "mode", label: "Mode", kind: "select", options: ["simplify", "factor", "expand"], defaultValue: "simplify" },
      ASSUME,
    ],
    example: { expression: "sin(x)^2 + cos(x)^2" },
  },
  {
    id: "differentiate",
    label: "Differentiate",
    tool: "math_differentiate",
    fields: [EXPR("x^3 * exp(x)"), VAR, { key: "order", label: "Order", kind: "integer", placeholder: "1", optional: true }],
    example: { expression: "x^3 * exp(x)" },
  },
  {
    id: "integrate",
    label: "Integrate",
    tool: "math_integrate",
    fields: [
      EXPR("sin(x)^2"),
      VAR,
      { key: "lower", label: "Lower", placeholder: "0", optional: true },
      { key: "upper", label: "Upper", placeholder: "pi", optional: true },
    ],
    example: { expression: "sin(x)^2" },
  },
  {
    id: "limit",
    label: "Limit",
    tool: "math_limit",
    fields: [
      EXPR("sin(x)/x"),
      VAR,
      { key: "point", label: "Point", placeholder: "0", optional: true },
      { key: "direction", label: "Direction", kind: "select", options: ["+-", "+", "-"], defaultValue: "+-" },
    ],
    example: { expression: "sin(x)/x", point: "0" },
  },
  {
    id: "evaluate",
    label: "Evaluate",
    tool: "math_evaluate",
    fields: [EXPR("pi"), { key: "precision", label: "Digits", kind: "integer", placeholder: "50", optional: true }],
    example: { expression: "pi", precision: "50" },
  },
  {
    id: "compare",
    label: "Compare",
    tool: "math_compare",
    fields: [
      { key: "left", label: "Left", placeholder: "(x + 1)^2" },
      { key: "right", label: "Right", placeholder: "x^2 + 2*x + 1" },
      ASSUME,
    ],
    example: { left: "(x + 1)^2", right: "x^2 + 2*x + 1" },
  },
  {
    id: "number_theory",
    label: "Number theory",
    tool: "math_number_theory",
    fields: [
      {
        key: "operation",
        label: "Operation",
        kind: "select",
        options: ["factorint", "isprime", "nextprime", "divisors", "primefactors", "totient"],
        defaultValue: "factorint",
      },
      // Sent as a decimal string so integers above 2^53 are never coerced
      // through JS float (the harness parses with Python int()).
      { key: "n", label: "n", kind: "integer", placeholder: "360" },
    ],
    example: { operation: "factorint", n: "360" },
  },
];

const INTEGER = /^-?\d+$/;

export type BuildResult = { ok: true; args: Record<string, unknown> } | { ok: false; error: string };

/** Turn raw form values into tool arguments, validating required/integer fields. */
export function buildArguments(op: Operation, values: Record<string, string>): BuildResult {
  const args: Record<string, unknown> = { ...(op.fixed ?? {}) };
  for (const f of op.fields) {
    const raw = (values[f.key] ?? f.defaultValue ?? "").trim();
    if (!raw) {
      if (!f.optional && f.kind !== "select") return { ok: false, error: `${f.label} is required` };
      continue;
    }
    if (f.kind === "integer") {
      if (!INTEGER.test(raw)) return { ok: false, error: `${f.label} must be an integer` };
      // Small integers go as JSON numbers (schema type), large ones as exact strings.
      const asNum = Number(raw);
      args[f.key] = Number.isSafeInteger(asNum) ? asNum : raw;
      continue;
    }
    args[f.key] = raw;
  }
  return { ok: true, args };
}

export function operationById(id: string): Operation {
  return OPERATIONS.find((o) => o.id === id) ?? OPERATIONS[0];
}
