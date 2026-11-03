/**
 * Thin client for the Rust bridge (src-tauri/src/bridge.rs), which keeps one
 * persistent `python -m axiom.mcp_server` process and speaks JSON-RPC 2.0 to
 * it. The desktop never re-implements mathematics: every result comes from
 * the harness.
 *
 * Tool responses cross the IPC boundary as raw JSON *text* and are decoded
 * with `parseExactJson`, so integers above 2^53 stay exact.
 */
import { invoke } from "@tauri-apps/api/core";
import type { MathResult } from "./contract";
import { parseExactJson } from "./exactJson";

export interface EngineStatus {
  running: boolean;
  python: string;
  working_dir: string;
  server_name?: string;
  server_version?: string;
  protocol_version?: string;
  tools: string[];
  stderr_tail: string[];
  last_error?: string;
}

export function isTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

export class BridgeError extends Error {}

interface ToolCallResult {
  structuredContent?: MathResult;
  content?: { type: string; text: string }[];
  isError?: boolean;
}

/** Decode the raw `tools/call` result text returned by the Rust bridge. */
export function decodeToolResult(tool: string, raw: string): MathResult {
  const result = parseExactJson<ToolCallResult>(raw);
  if (result.structuredContent) return result.structuredContent;
  // Server-side exception path: no structuredContent, only an error text blob.
  const text = result.content?.[0]?.text ?? "unknown engine error";
  let message = text;
  try {
    message = parseExactJson<{ error?: string }>(text).error ?? text;
  } catch {
    /* keep raw text */
  }
  return {
    kind: tool.replace(/^math_/, ""),
    input: "",
    ok: false,
    guarantee: "unverified",
    error: message,
  };
}

export async function callTool(tool: string, args: Record<string, unknown>): Promise<MathResult> {
  if (!isTauri()) {
    throw new BridgeError(
      "AXIOM Desktop must run inside Tauri (`npm run tauri dev`); the browser preview has no engine.",
    );
  }
  let raw: string;
  try {
    raw = await invoke<string>("axiom_call", { tool, arguments: args });
  } catch (e) {
    throw new BridgeError(String(e));
  }
  return decodeToolResult(tool, raw);
}

export async function engineStatus(): Promise<EngineStatus> {
  if (!isTauri()) {
    return {
      running: false,
      python: "n/a (browser preview)",
      working_dir: "n/a",
      tools: [],
      stderr_tail: [],
      last_error: "Not running inside Tauri — start with `npm run tauri dev`.",
    };
  }
  return invoke<EngineStatus>("axiom_status");
}

export async function restartEngine(): Promise<EngineStatus> {
  return invoke<EngineStatus>("axiom_restart");
}
