import { useCallback, useEffect, useState } from "react";
import { Calculator, type CalcRun } from "./components/Calculator";
import { EngineView } from "./components/EngineView";
import { HistoryView } from "./components/HistoryView";
import { engineStatus, restartEngine, type EngineStatus } from "./lib/axiom";
import type { MathResult } from "./lib/contract";
import { evidenceBundle, loadHistory, newEntryId, saveHistory, type HistoryEntry } from "./lib/history";

type View = "calculator" | "history" | "engine";

interface NavItem {
  id: View | string;
  label: string;
  enabled: boolean;
}

// Phase 1 (MVP) modules are enabled; later phases are shown but disabled so
// the UI never implies functionality that does not exist yet.
const NAV: NavItem[] = [
  { id: "calculator", label: "Calculator", enabled: true },
  { id: "history", label: "History", enabled: true },
  { id: "engine", label: "Engine Manager", enabled: true },
  { id: "investigations", label: "Investigations", enabled: false },
  { id: "proof-graph", label: "Proof Graph", enabled: false },
  { id: "verification", label: "Verification", enabled: false },
  { id: "notebooks", label: "Notebooks", enabled: false },
  { id: "ai-research", label: "AI Research", enabled: false },
];

function download(filename: string, text: string) {
  const blob = new Blob([text], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function App() {
  const [view, setView] = useState<View>("calculator");
  const [history, setHistory] = useState<HistoryEntry[]>(() => loadHistory());
  const [current, setCurrent] = useState<HistoryEntry | null>(null);
  const [calcKey, setCalcKey] = useState(0);
  const [status, setStatus] = useState<EngineStatus | null>(null);

  const refresh = useCallback(async () => {
    try {
      setStatus(await engineStatus());
    } catch (e) {
      setStatus({ running: false, python: "?", working_dir: "?", tools: [], stderr_tail: [], last_error: String(e) });
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => saveHistory(history), [history]);

  function onResult(run: CalcRun) {
    const entry: HistoryEntry = { id: newEntryId(), timestamp: new Date().toISOString(), ...run };
    setCurrent(entry);
    setHistory((h) => [entry, ...h]);
    if (!status?.running) void refresh();
  }

  function exportEntry(entry: HistoryEntry) {
    download(`axiom-evidence-${entry.id}.json`, evidenceBundle(entry));
  }

  function openEntry(entry: HistoryEntry) {
    setCurrent(entry);
    setCalcKey((k) => k + 1);
    setView("calculator");
  }

  async function restart() {
    setStatus(null);
    try {
      setStatus(await restartEngine());
    } catch (e) {
      setStatus({ running: false, python: "?", working_dir: "?", tools: [], stderr_tail: [], last_error: String(e) });
    }
  }

  const currentResult: MathResult | null = current?.result ?? null;

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="logo">AXIOM</div>
          <div className="muted small">Research Workspace</div>
        </div>
        <nav>
          {NAV.map((item) => (
            <button
              key={item.id}
              className={`nav-item${view === item.id ? " active" : ""}`}
              disabled={!item.enabled}
              title={item.enabled ? undefined : "Planned for a later phase"}
              onClick={() => item.enabled && setView(item.id as View)}
            >
              {item.label}
              {!item.enabled && <span className="soon">soon</span>}
            </button>
          ))}
        </nav>
        <button className="engine-pill" onClick={() => setView("engine")}>
          <span className={`dot ${status?.running ? "on" : "off"}`} />
          {status === null ? "Checking engine…" : status.running ? "Engine ready" : "Engine offline"}
          <div className="muted small">AXIOM Core · Local</div>
        </button>
      </aside>

      <main className="content">
        {view === "calculator" && (
          <Calculator
            key={calcKey}
            initial={current ? { operation: current.operation, values: current.values } : null}
            current={currentResult}
            onResult={onResult}
            onExport={() => current && exportEntry(current)}
          />
        )}
        {view === "history" && (
          <HistoryView
            entries={history}
            onOpen={openEntry}
            onExport={exportEntry}
            onClear={() => {
              setHistory([]);
              setCurrent(null);
            }}
          />
        )}
        {view === "engine" && <EngineView status={status} onRefresh={refresh} onRestart={restart} />}
      </main>
    </div>
  );
}
