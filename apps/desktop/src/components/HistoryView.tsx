import { guaranteeMeta, isVerifiedClaim } from "../lib/contract";
import type { HistoryEntry } from "../lib/history";
import { GuaranteeBadge } from "./ResultCard";

interface Props {
  entries: HistoryEntry[];
  onOpen: (entry: HistoryEntry) => void;
  onExport: (entry: HistoryEntry) => void;
  onClear: () => void;
}

export function HistoryView({ entries, onOpen, onExport, onClear }: Props) {
  return (
    <div className="page">
      <div className="page-head">
        <h1>History</h1>
        {entries.length > 0 && (
          <button className="ghost danger" onClick={onClear}>
            Clear history
          </button>
        )}
      </div>
      {entries.length === 0 ? (
        <p className="muted">No computations yet. Results from the Calculator appear here.</p>
      ) : (
        <table className="history">
          <thead>
            <tr>
              <th>When</th>
              <th>Tool</th>
              <th>Input</th>
              <th>Result</th>
              <th>Guarantee</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {entries.map((e) => (
              <tr key={e.id}>
                <td className="small muted">{new Date(e.timestamp).toLocaleString()}</td>
                <td className="mono small">{e.tool}</td>
                <td className="mono small clip">{e.result.input}</td>
                <td className="mono small clip">{e.result.ok ? e.result.value_str : `error: ${e.result.error}`}</td>
                <td>
                  <GuaranteeBadge level={e.result.guarantee} />
                  {!isVerifiedClaim(e.result) && guaranteeMeta(e.result.guarantee).mathematicalClaim && (
                    <span className="badge tone-weak">check failed</span>
                  )}
                </td>
                <td className="row-actions">
                  <button className="ghost" onClick={() => onOpen(e)}>
                    Open
                  </button>
                  <button className="ghost" onClick={() => onExport(e)}>
                    Export
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
