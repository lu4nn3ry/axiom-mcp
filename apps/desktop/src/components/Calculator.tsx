import { useState, type FormEvent } from "react";
import { BridgeError, callTool } from "../lib/axiom";
import type { MathResult } from "../lib/contract";
import { buildArguments, OPERATIONS, operationById } from "../lib/operations";
import { ResultCard } from "./ResultCard";

export interface CalcRun {
  operation: string;
  tool: string;
  arguments: Record<string, unknown>;
  values: Record<string, string>;
  result: MathResult;
}

interface Props {
  initial?: { operation: string; values: Record<string, string> } | null;
  current: MathResult | null;
  onResult: (run: CalcRun) => void;
  onExport: () => void;
}

export function Calculator({ initial, current, onResult, onExport }: Props) {
  const [opId, setOpId] = useState(initial?.operation ?? OPERATIONS[0].id);
  const [values, setValues] = useState<Record<string, string>>(
    initial?.values ?? { ...OPERATIONS[0].example },
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const op = operationById(opId);

  function selectOp(id: string) {
    setOpId(id);
    setValues({ ...operationById(id).example });
    setError(null);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    const built = buildArguments(op, values);
    if (!built.ok) {
      setError(built.error);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await callTool(op.tool, built.args);
      onResult({ operation: op.id, tool: op.tool, arguments: built.args, values: { ...values }, result });
    } catch (err) {
      setError(err instanceof BridgeError ? err.message : `Unexpected error: ${String(err)}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <h1>Calculator</h1>
      <p className="muted">
        Every result is computed and independently checked by the AXIOM harness. The badge shows the
        guarantee it actually earned.
      </p>

      <div className="tabs" role="tablist">
        {OPERATIONS.map((o) => (
          <button
            key={o.id}
            role="tab"
            aria-selected={o.id === op.id}
            className={o.id === op.id ? "tab active" : "tab"}
            onClick={() => selectOp(o.id)}
          >
            {o.label}
          </button>
        ))}
      </div>

      <form className="card form" onSubmit={submit}>
        {op.fields.map((f) => (
          <label key={f.key} className={f.key === "expression" || f.key === "left" || f.key === "right" ? "wide" : ""}>
            <span>
              {f.label}
              {f.optional && <em className="muted"> (optional)</em>}
            </span>
            {f.kind === "select" ? (
              <select
                value={values[f.key] ?? f.defaultValue ?? ""}
                onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
              >
                {f.options?.map((o) => (
                  <option key={o} value={o}>
                    {o}
                  </option>
                ))}
              </select>
            ) : (
              <input
                className="mono"
                spellCheck={false}
                inputMode={f.kind === "integer" ? "numeric" : undefined}
                placeholder={f.placeholder}
                value={values[f.key] ?? ""}
                onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
              />
            )}
          </label>
        ))}
        <div className="form-actions">
          <span className="mono muted small">{op.tool}</span>
          <button type="submit" className="primary" disabled={busy}>
            {busy ? "Computing…" : "Compute & verify"}
          </button>
        </div>
      </form>

      {error && <div className="alert error">{error}</div>}
      {current && <ResultCard result={current} onExport={onExport} />}
    </div>
  );
}
