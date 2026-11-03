/**
 * TypeScript mirror of the AXIOM `MathResult` contract (src/axiom/contract.py).
 *
 * The desktop client never re-derives mathematical status: it only displays
 * what the harness returned, and it fails closed — anything that is not a
 * mathematical-claim guarantee backed by `verification.passed === true` is
 * rendered as NOT verified.
 */

export type GuaranteeLevel =
  | "formal-proof"
  | "exact-symbolic"
  | "verified-substitution"
  | "numerical-approximation"
  | "structural-parse"
  | "catalog-lookup"
  | "sampled-visualization"
  | "heuristic"
  | "unverified";

export type EpistemicState = "proof" | "approximation" | "refutation" | "inconclusive";

export interface Evidence {
  engine?: string;
  engine_version?: string;
  method?: string;
  steps?: string[];
  limitations?: string[];
  reproducible_with?: string;
  [key: string]: unknown;
}

export interface Verification {
  kind: string;
  passed: boolean;
  detail?: string;
  checks?: number;
  max_error?: number;
  data?: Record<string, unknown>;
}

export interface MathResult {
  kind: string;
  input: string;
  ok: boolean;
  epistemic_state?: EpistemicState;
  value?: unknown;
  value_str?: string;
  latex?: string;
  variables?: string[];
  guarantee: GuaranteeLevel | string;
  evidence?: Evidence;
  verification?: Verification;
  warnings?: string[];
  error?: string;
}

export interface GuaranteeMeta {
  label: string;
  rank: number;
  tone: "proof" | "exact" | "subst" | "numeric" | "operational" | "weak";
  mathematicalClaim: boolean;
  description: string;
}

export const GUARANTEES: Record<GuaranteeLevel, GuaranteeMeta> = {
  "formal-proof": {
    label: "Formal proof",
    rank: 5,
    tone: "proof",
    mathematicalClaim: true,
    description: "Machine-checked by the Lean 4 kernel with no sorry and only trusted axioms.",
  },
  "exact-symbolic": {
    label: "Exact symbolic",
    rank: 4,
    tone: "exact",
    mathematicalClaim: true,
    description: "Verified symbolic identity (canonical reduction to 0 plus spot-checks).",
  },
  "verified-substitution": {
    label: "Verified substitution",
    rank: 3,
    tone: "subst",
    mathematicalClaim: true,
    description: "Exact algebraic/rational substitution verified independently.",
  },
  "numerical-approximation": {
    label: "Numerical approximation",
    rank: 2,
    tone: "numeric",
    mathematicalClaim: true,
    description: "Verified numerically within the declared max_error tolerance — not a proof.",
  },
  "structural-parse": {
    label: "Structural parse",
    rank: 0,
    tone: "operational",
    mathematicalClaim: false,
    description: "Operational state: the input was parsed; no mathematical claim is made.",
  },
  "catalog-lookup": {
    label: "Catalog lookup",
    rank: 0,
    tone: "operational",
    mathematicalClaim: false,
    description: "Operational state: retrieved from a catalog; not independently verified.",
  },
  "sampled-visualization": {
    label: "Sampled visualization",
    rank: 0,
    tone: "operational",
    mathematicalClaim: false,
    description: "Operational state: a sampled plot; not a mathematical claim.",
  },
  heuristic: {
    label: "Heuristic",
    rank: 1,
    tone: "weak",
    mathematicalClaim: false,
    description: "Plausible output whose independent check was inconclusive. Do not treat as proven.",
  },
  unverified: {
    label: "Unverified",
    rank: 0,
    tone: "weak",
    mathematicalClaim: false,
    description: "Raw, unverified, refuted, or failed computation.",
  },
};

export function guaranteeMeta(level: string): GuaranteeMeta {
  return (GUARANTEES as Record<string, GuaranteeMeta>)[level] ?? GUARANTEES.unverified;
}

/**
 * Fail-closed check: a result is "verified" for display purposes only when it
 * succeeded, carries a mathematical-claim guarantee, AND its independent
 * verification passed. Mirrors `MathResult.__post_init__` in contract.py.
 */
export function isVerifiedClaim(r: MathResult): boolean {
  return (
    r.ok === true &&
    guaranteeMeta(r.guarantee).mathematicalClaim &&
    r.verification?.passed === true
  );
}

export const EPISTEMIC_LABELS: Record<EpistemicState, string> = {
  proof: "PROOF",
  approximation: "APPROXIMATION",
  refutation: "REFUTATION",
  inconclusive: "INCONCLUSIVE",
};
