import type { EngineStatus } from "../lib/axiom";

interface Props {
  status: EngineStatus | null;
  onRefresh: () => void;
  onRestart: () => void;
}

export function EngineView({ status, onRefresh, onRestart }: Props) {
  return (
    <div className="page">
      <div className="page-head">
        <h1>Engine Manager</h1>
        <div>
          <button className="ghost" onClick={onRefresh}>
            Refresh
          </button>
          <button className="ghost" onClick={onRestart}>
            Restart harness
          </button>
        </div>
      </div>
      {!status ? (
        <p className="muted">Querying engine…</p>
      ) : (
        <>
          <section className="card">
            <dl className="kv">
              <dt>Status</dt>
              <dd className={status.running ? "pass" : "fail"}>{status.running ? "running" : "stopped"}</dd>
              <dt>Server</dt>
              <dd>
                {status.server_name ?? "—"} {status.server_version ?? ""}
              </dd>
              <dt>Protocol</dt>
              <dd className="mono">{status.protocol_version ?? "—"}</dd>
              <dt>Python</dt>
              <dd className="mono">{status.python}</dd>
              <dt>Working dir</dt>
              <dd className="mono">{status.working_dir}</dd>
              <dt>Tools</dt>
              <dd>{status.tools.length}</dd>
            </dl>
            {status.last_error && <div className="alert error small">{status.last_error}</div>}
            <p className="small muted">
              Override the interpreter with <code>AXIOM_PYTHON</code> and the harness source path with{" "}
              <code>AXIOM_SRC</code>. Lean 4, SageMath and Julia are discovered by the harness itself
              (<code>axiom doctor</code>).
            </p>
          </section>
          {status.tools.length > 0 && (
            <section className="card">
              <h4>MCP tools</h4>
              <div className="chips">
                {status.tools.map((t) => (
                  <span key={t} className="chip mono">
                    {t}
                  </span>
                ))}
              </div>
            </section>
          )}
          {status.stderr_tail.length > 0 && (
            <section className="card">
              <h4>Harness stderr (tail)</h4>
              <pre className="raw">{status.stderr_tail.join("\n")}</pre>
            </section>
          )}
        </>
      )}
    </div>
  );
}
