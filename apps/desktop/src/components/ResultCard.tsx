import { useState } from "react";
import {
  EPISTEMIC_LABELS,
  guaranteeMeta,
  isVerifiedClaim,
  type EpistemicState,
  type MathResult,
} from "../lib/contract";
import { Latex } from "./Latex";

interface Props {
  result: MathResult;
  onExport?: () => void;
}

export function GuaranteeBadge({ level }: { level: string }) {
  const meta = guaranteeMeta(level);
  return (
    <span className={`badge tone-${meta.tone}`} title={meta.description}>
      {meta.label}
    </span>
  );
}

export function ResultCard({ result, onExport }: Props) {
  const [showRaw, setShowRaw] = useState(false);
  const verified = isVerifiedClaim(result);
  const meta = guaranteeMeta(result.guarantee);
  const state = result.epistemic_state as EpistemicState | undefined;

  return (
    <section className="card result">
      <header className="result-head">
        <div>
          <div className="eyebrow">{result.kind.replace(/_/g, " ")}</div>
          <div className="mono input-echo">{result.input}</div>
        </div>
        <div className="badges">
          {state && <span className={`badge state-${state}`}>{EPISTEMIC_LABELS[state] ?? state}</span>}
          <GuaranteeBadge level={result.guarantee} />
        </div>
      </header>

      {!result.ok ? (
        <div className="alert error">
          <strong>Engine error.</strong> {result.error ?? "The computation failed."}
        </div>
      ) : (
        <>
          <div className="result-value">
            {result.latex ? <Latex tex={result.latex} /> : <code>{result.value_str}</code>}
          </div>
          {result.latex && result.value_str && <div className="mono muted small">{result.value_str}</div>}

          {verified ? (
            <div className="alert ok">
              <strong>Independently verified</strong> — {meta.description}
            </div>
          ) : (
            <div className="alert warn">
              <strong>Not verified as a mathematical claim.</strong>{" "}
              {meta.mathematicalClaim
                ? "The independent verification did not pass."
                : meta.description}{" "}
              Do not present this result as proven.
            </div>
          )}
        </>
      )}

      {result.verification && (
        <div className="block">
          <h4>Verification</h4>
          <dl className="kv">
            <dt>Kind</dt>
            <dd className="mono">{result.verification.kind}</dd>
            <dt>Passed</dt>
            <dd className={result.verification.passed ? "pass" : "fail"}>
              {result.verification.passed ? "yes" : "no"}
            </dd>
            {result.verification.checks !== undefined && (
              <>
                <dt>Checks</dt>
                <dd>{result.verification.checks}</dd>
              </>
            )}
            {result.verification.max_error !== undefined && (
              <>
                <dt>Max error</dt>
                <dd className="mono">{String(result.verification.max_error)}</dd>
              </>
            )}
          </dl>
          {result.verification.detail && <p className="small">{result.verification.detail}</p>}
        </div>
      )}

      {result.evidence && (
        <div className="block">
          <h4>Evidence</h4>
          <dl className="kv">
            {result.evidence.engine && (
              <>
                <dt>Engine</dt>
                <dd>
                  {result.evidence.engine}
                  {result.evidence.engine_version ? ` ${result.evidence.engine_version}` : ""}
                </dd>
              </>
            )}
            {result.evidence.method && (
              <>
                <dt>Method</dt>
                <dd>{result.evidence.method}</dd>
              </>
            )}
            {result.evidence.reproducible_with && (
              <>
                <dt>Reproduce</dt>
                <dd className="mono">{result.evidence.reproducible_with}</dd>
              </>
            )}
          </dl>
          {result.evidence.steps && result.evidence.steps.length > 0 && (
            <ol className="steps mono small">
              {result.evidence.steps.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ol>
          )}
          {result.evidence.limitations && result.evidence.limitations.length > 0 && (
            <ul className="small muted">
              {result.evidence.limitations.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {result.warnings && result.warnings.length > 0 && (
        <div className="alert warn small">
          {result.warnings.map((w, i) => (
            <div key={i}>⚠ {w}</div>
          ))}
        </div>
      )}

      <footer className="result-actions">
        <button className="ghost" onClick={() => setShowRaw((v) => !v)}>
          {showRaw ? "Hide" : "Show"} raw JSON
        </button>
        {onExport && (
          <button className="ghost" onClick={onExport}>
            Export evidence
          </button>
        )}
      </footer>
      {showRaw && <pre className="raw">{JSON.stringify(result, null, 2)}</pre>}
    </section>
  );
}
