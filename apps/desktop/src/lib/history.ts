/**
 * Local computation history. Each entry stores the exact tool call and the
 * full MathResult returned by the harness, so it can be re-run or exported
 * as evidence. Persisted in the webview's localStorage (MVP; a harness-side
 * session store — ADR-0005 — is the Phase 2 target).
 */
import type { MathResult } from "./contract";

export interface HistoryEntry {
  id: string;
  timestamp: string;
  operation: string;
  tool: string;
  arguments: Record<string, unknown>;
  values: Record<string, string>;
  result: MathResult;
}

const KEY = "axiom.desktop.history.v1";
const MAX_ENTRIES = 200;

export function loadHistory(): HistoryEntry[] {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as HistoryEntry[]) : [];
  } catch {
    return [];
  }
}

export function saveHistory(entries: HistoryEntry[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(entries.slice(0, MAX_ENTRIES)));
  } catch {
    /* storage full or unavailable: history stays in memory only */
  }
}

export function newEntryId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

/** Evidence bundle for one calculation, suitable for archiving or sharing. */
export function evidenceBundle(entry: HistoryEntry): string {
  return JSON.stringify(
    {
      format: "axiom-desktop-evidence/v1",
      exported_at: new Date().toISOString(),
      computed_at: entry.timestamp,
      tool: entry.tool,
      arguments: entry.arguments,
      result: entry.result,
    },
    null,
    2,
  );
}
