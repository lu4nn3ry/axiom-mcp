//! Persistent JSON-RPC 2.0 bridge to the AXIOM Harness (ADR-0034).
//!
//! One long-lived `python -m axiom.mcp_server` child process is kept per
//! application instance; requests are written as single JSON lines on its
//! stdin and responses are read line-by-line from its stdout. Starting a
//! fresh interpreter per calculation (≈1 s of SymPy import) is avoided.
//!
//! Design invariants:
//!
//! * **Serialized requests.** A mutex guarantees at most one request in
//!   flight. The harness emits some transport errors (rate limit, oversized
//!   message, parse error) with `"id": null`; serialization makes those
//!   unambiguously attributable to the pending request.
//! * **Exact payloads.** The `result` member is captured as a
//!   [`serde_json::value::RawValue`] and forwarded verbatim, so integers
//!   above 2^53 are never re-encoded through `f64` (CLAUDE.md §3.3).
//! * **Server-side allowlist.** Only tool names advertised by the harness's
//!   own `tools/list` can be called.
//! * **Fail-closed timeouts.** A request that exceeds the timeout kills the
//!   child (it may be stuck in a runaway computation); the next call
//!   transparently respawns it.

use std::collections::VecDeque;
use std::io::{BufRead, BufReader, Read, Write};
use std::path::PathBuf;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

use serde::{Deserialize, Serialize};
use serde_json::value::RawValue;
use serde_json::{json, Value};

const STDERR_TAIL_LINES: usize = 200;
const DEFAULT_TIMEOUT_SECS: u64 = 120;
const INIT_TIMEOUT_SECS: u64 = 60;

/// How to launch the harness.
#[derive(Debug, Clone)]
pub struct BridgeConfig {
    /// Python interpreter (`AXIOM_PYTHON`, default `python`/`python3`).
    pub python: String,
    /// Directory prepended to `PYTHONPATH` (the repo's `src/` in dev builds).
    pub pythonpath: Option<PathBuf>,
    /// Working directory of the harness. The MCP file sandbox (ADR-0018)
    /// authorizes `Path.cwd()`, so this is the user's AXIOM workspace.
    pub working_dir: PathBuf,
    /// Per-request timeout.
    pub timeout: Duration,
}

impl BridgeConfig {
    /// Build the configuration from environment variables with sensible defaults.
    pub fn from_env(default_working_dir: PathBuf) -> Self {
        let python = std::env::var("AXIOM_PYTHON").unwrap_or_else(|_| {
            if cfg!(windows) { "python".into() } else { "python3".into() }
        });
        let pythonpath = std::env::var_os("AXIOM_SRC")
            .map(PathBuf::from)
            .or_else(dev_source_dir);
        let working_dir = std::env::var_os("AXIOM_WORKSPACE")
            .map(PathBuf::from)
            .unwrap_or(default_working_dir);
        let timeout = std::env::var("AXIOM_DESKTOP_TIMEOUT_SECS")
            .ok()
            .and_then(|s| s.parse::<u64>().ok())
            .filter(|s| *s > 0)
            .unwrap_or(DEFAULT_TIMEOUT_SECS);
        Self { python, pythonpath, working_dir, timeout: Duration::from_secs(timeout) }
    }
}

/// In debug builds, use the monorepo's `src/` so `npm run tauri dev` works
/// without `pip install -e .`.
pub fn dev_source_dir() -> Option<PathBuf> {
    if !cfg!(debug_assertions) {
        return None;
    }
    let p = repo_root()?.join("src");
    p.join("axiom").join("mcp_server.py").is_file().then_some(p)
}

/// Monorepo root (`apps/desktop/src-tauri/../../..`) when it exists.
pub fn repo_root() -> Option<PathBuf> {
    let p = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("..").join("..");
    let p = p.canonicalize().ok()?;
    Some(strip_verbatim(p))
}

/// Python on Windows mishandles `\\?\` verbatim prefixes in sys.path.
fn strip_verbatim(p: PathBuf) -> PathBuf {
    let s = p.to_string_lossy();
    match s.strip_prefix(r"\\?\") {
        Some(rest) if !rest.starts_with("UNC") => PathBuf::from(rest),
        _ => p,
    }
}

/// Snapshot reported to the UI's Engine Manager.
#[derive(Debug, Clone, Serialize, Default)]
pub struct EngineStatus {
    pub running: bool,
    pub python: String,
    pub working_dir: String,
    pub server_name: Option<String>,
    pub server_version: Option<String>,
    pub protocol_version: Option<String>,
    pub tools: Vec<String>,
    pub stderr_tail: Vec<String>,
    pub last_error: Option<String>,
}

#[derive(Deserialize)]
struct RpcResponse<'a> {
    #[serde(default)]
    id: Option<Value>,
    #[serde(borrow, default)]
    result: Option<&'a RawValue>,
    #[serde(default)]
    error: Option<RpcError>,
}

#[derive(Deserialize, Debug)]
struct RpcError {
    code: i64,
    message: String,
}

/// Outcome of matching one stdout line against the pending request id.
#[derive(Debug, PartialEq)]
pub enum LineOutcome {
    /// The awaited result, as exact JSON text.
    Result(String),
    /// A JSON-RPC error addressed to this request (or to `id: null`).
    Error(String),
    /// Not ours (non-JSON noise or a different id): keep reading.
    Ignore,
}

/// Classify a response line for request `want_id`.
pub fn classify_line(line: &str, want_id: u64) -> LineOutcome {
    let Ok(resp) = serde_json::from_str::<RpcResponse>(line) else {
        return LineOutcome::Ignore;
    };
    let ours = match &resp.id {
        None | Some(Value::Null) => true, // transport-level error; requests are serialized
        Some(id) => id.as_u64() == Some(want_id),
    };
    if !ours {
        return LineOutcome::Ignore;
    }
    if let Some(err) = resp.error {
        return LineOutcome::Error(format!("JSON-RPC error {}: {}", err.code, err.message));
    }
    match resp.result {
        Some(raw) => LineOutcome::Result(raw.get().to_owned()),
        None => LineOutcome::Error("JSON-RPC response carried neither result nor error".into()),
    }
}

struct Process {
    child: Child,
    stdin: ChildStdin,
    lines: Receiver<String>,
    next_id: u64,
    server_name: Option<String>,
    server_version: Option<String>,
    protocol_version: Option<String>,
    tools: Vec<String>,
}

impl Drop for Process {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

struct State {
    proc: Option<Process>,
    last_error: Option<String>,
}

/// Thread-safe handle to the harness process.
pub struct Bridge {
    config: BridgeConfig,
    state: Mutex<State>,
    stderr_tail: Arc<Mutex<VecDeque<String>>>,
}

fn spawn_line_reader<R: Read + Send + 'static>(stream: R, sink: impl Fn(String) -> bool + Send + 'static) {
    thread::spawn(move || {
        let mut reader = BufReader::new(stream);
        let mut buf = Vec::new();
        loop {
            buf.clear();
            match reader.read_until(b'\n', &mut buf) {
                Ok(0) | Err(_) => break,
                Ok(_) => {
                    let line = String::from_utf8_lossy(&buf).trim_end_matches(['\r', '\n']).to_owned();
                    if !sink(line) {
                        break;
                    }
                }
            }
        }
    });
}

impl Bridge {
    pub fn new(config: BridgeConfig) -> Self {
        Self {
            config,
            state: Mutex::new(State { proc: None, last_error: None }),
            stderr_tail: Arc::new(Mutex::new(VecDeque::with_capacity(STDERR_TAIL_LINES))),
        }
    }

    fn stderr_snapshot(&self) -> Vec<String> {
        self.stderr_tail.lock().map(|q| q.iter().cloned().collect()).unwrap_or_default()
    }

    fn stderr_hint(&self) -> String {
        let tail = self.stderr_snapshot();
        let last: Vec<_> = tail.iter().rev().take(6).rev().cloned().collect();
        if last.is_empty() { String::new() } else { format!("\nharness stderr:\n{}", last.join("\n")) }
    }

    fn spawn(&self) -> Result<Process, String> {
        let cfg = &self.config;
        let mut cmd = Command::new(&cfg.python);
        cmd.args(["-m", "axiom.mcp_server"])
            .current_dir(&cfg.working_dir)
            .env("PYTHONIOENCODING", "utf-8")
            .env("PYTHONUNBUFFERED", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());
        if let Some(src) = &cfg.pythonpath {
            let mut paths = vec![src.clone()];
            if let Some(existing) = std::env::var_os("PYTHONPATH") {
                paths.extend(std::env::split_paths(&existing));
            }
            if let Ok(joined) = std::env::join_paths(paths) {
                cmd.env("PYTHONPATH", joined);
            }
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            cmd.creation_flags(CREATE_NO_WINDOW);
        }

        let mut child = cmd.spawn().map_err(|e| {
            format!(
                "could not start `{} -m axiom.mcp_server` in {}: {e}. \
                 Install the harness (`pip install -e .`) or set AXIOM_PYTHON / AXIOM_SRC.",
                cfg.python,
                cfg.working_dir.display()
            )
        })?;
        let stdin = child.stdin.take().ok_or("child stdin unavailable")?;
        let stdout = child.stdout.take().ok_or("child stdout unavailable")?;
        let stderr = child.stderr.take().ok_or("child stderr unavailable")?;

        let (tx, rx) = mpsc::channel::<String>();
        spawn_line_reader(stdout, move |line| tx.send(line).is_ok());
        let tail = Arc::clone(&self.stderr_tail);
        spawn_line_reader(stderr, move |line| {
            if let Ok(mut q) = tail.lock() {
                if q.len() >= STDERR_TAIL_LINES {
                    q.pop_front();
                }
                q.push_back(line);
            }
            true
        });

        let mut proc = Process {
            child,
            stdin,
            lines: rx,
            next_id: 1,
            server_name: None,
            server_version: None,
            protocol_version: None,
            tools: Vec::new(),
        };

        let init_timeout = Duration::from_secs(INIT_TIMEOUT_SECS);
        let init = Self::request(
            &mut proc,
            "initialize",
            json!({
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "axiom-desktop", "version": env!("CARGO_PKG_VERSION")}
            }),
            init_timeout,
        )?;
        let init: Value = serde_json::from_str(&init).map_err(|e| format!("bad initialize result: {e}"))?;
        proc.protocol_version = init["protocolVersion"].as_str().map(str::to_owned);
        proc.server_name = init["serverInfo"]["name"].as_str().map(str::to_owned);
        proc.server_version = init["serverInfo"]["version"].as_str().map(str::to_owned);
        Self::notify(&mut proc, "notifications/initialized")?;

        let tools = Self::request(&mut proc, "tools/list", json!({}), init_timeout)?;
        let tools: Value = serde_json::from_str(&tools).map_err(|e| format!("bad tools/list result: {e}"))?;
        proc.tools = tools["tools"]
            .as_array()
            .map(|a| a.iter().filter_map(|t| t["name"].as_str().map(str::to_owned)).collect())
            .unwrap_or_default();
        Ok(proc)
    }

    fn write_line(proc: &mut Process, msg: &Value) -> Result<(), String> {
        let mut line = serde_json::to_string(msg).map_err(|e| e.to_string())?;
        line.push('\n');
        proc.stdin
            .write_all(line.as_bytes())
            .and_then(|_| proc.stdin.flush())
            .map_err(|e| format!("harness stdin closed: {e}"))
    }

    fn notify(proc: &mut Process, method: &str) -> Result<(), String> {
        Self::write_line(proc, &json!({"jsonrpc": "2.0", "method": method}))
    }

    /// Send one request and wait for its matching response (raw `result` text).
    fn request(proc: &mut Process, method: &str, params: Value, timeout: Duration) -> Result<String, String> {
        let id = proc.next_id;
        proc.next_id += 1;
        Self::write_line(proc, &json!({"jsonrpc": "2.0", "id": id, "method": method, "params": params}))?;
        let deadline = Instant::now() + timeout;
        loop {
            let remaining = deadline.saturating_duration_since(Instant::now());
            match proc.lines.recv_timeout(remaining) {
                Ok(line) => match classify_line(&line, id) {
                    LineOutcome::Result(raw) => return Ok(raw),
                    LineOutcome::Error(e) => return Err(e),
                    LineOutcome::Ignore => continue,
                },
                Err(RecvTimeoutError::Timeout) => {
                    return Err(format!("TIMEOUT: `{method}` exceeded {} s", timeout.as_secs()))
                }
                Err(RecvTimeoutError::Disconnected) => return Err("harness process exited".into()),
            }
        }
    }

    fn ensure_started<'a>(&self, st: &'a mut State) -> Result<&'a mut Process, String> {
        let alive = match st.proc.as_mut() {
            Some(p) => matches!(p.child.try_wait(), Ok(None)),
            None => false,
        };
        if !alive {
            st.proc = None;
            match self.spawn() {
                Ok(p) => {
                    st.proc = Some(p);
                    st.last_error = None;
                }
                Err(e) => {
                    let msg = format!("{e}{}", self.stderr_hint());
                    st.last_error = Some(msg.clone());
                    return Err(msg);
                }
            }
        }
        Ok(st.proc.as_mut().expect("process present after start"))
    }

    /// Call an AXIOM MCP tool; returns the exact `tools/call` result JSON text.
    pub fn call_tool(&self, tool: &str, arguments: Value) -> Result<String, String> {
        if !arguments.is_object() {
            return Err("tool arguments must be a JSON object".into());
        }
        let mut st = self.state.lock().map_err(|_| "bridge state poisoned")?;
        let timeout = self.config.timeout;
        let proc = self.ensure_started(&mut st)?;
        if !proc.tools.iter().any(|t| t == tool) {
            return Err(format!("unknown tool {tool:?}: not advertised by the harness tools/list"));
        }
        let outcome = Self::request(proc, "tools/call", json!({"name": tool, "arguments": arguments}), timeout);
        if let Err(e) = &outcome {
            // Fail closed: a timed-out or broken process is discarded (Drop kills it).
            if e.starts_with("TIMEOUT") || e.contains("exited") || e.contains("stdin closed") {
                st.proc = None;
                let msg = format!("{e}; harness restarted on next call{}", self.stderr_hint());
                st.last_error = Some(msg.clone());
                return Err(msg);
            }
        }
        outcome
    }

    /// Start the harness if needed and report its status.
    pub fn status(&self) -> EngineStatus {
        let mut st = match self.state.lock() {
            Ok(s) => s,
            Err(_) => return EngineStatus { last_error: Some("bridge state poisoned".into()), ..Default::default() },
        };
        let _ = self.ensure_started(&mut st);
        let mut s = EngineStatus {
            running: st.proc.is_some(),
            python: self.config.python.clone(),
            working_dir: self.config.working_dir.display().to_string(),
            stderr_tail: self.stderr_snapshot(),
            last_error: st.last_error.clone(),
            ..Default::default()
        };
        if let Some(p) = &st.proc {
            s.server_name = p.server_name.clone();
            s.server_version = p.server_version.clone();
            s.protocol_version = p.protocol_version.clone();
            s.tools = p.tools.clone();
        }
        s
    }

    /// Kill and respawn the harness.
    pub fn restart(&self) -> EngineStatus {
        self.shutdown();
        self.status()
    }

    /// Terminate the harness process (called on application exit).
    pub fn shutdown(&self) {
        if let Ok(mut st) = self.state.lock() {
            st.proc = None;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const BIG: &str = "9007199254740993"; // 2^53 + 1

    #[test]
    fn classify_matches_id_and_preserves_exact_integers() {
        let line = format!(r#"{{"jsonrpc":"2.0","id":7,"result":{{"n":{BIG},"s":"ok"}}}}"#);
        assert_eq!(classify_line(&line, 7), LineOutcome::Result(format!(r#"{{"n":{BIG},"s":"ok"}}"#)));
        assert_eq!(classify_line(&line, 8), LineOutcome::Ignore);
    }

    #[test]
    fn classify_attributes_null_id_errors_to_pending_request() {
        let line = r#"{"jsonrpc":"2.0","id":null,"error":{"code":-32000,"message":"Rate limit exceeded"}}"#;
        match classify_line(line, 3) {
            LineOutcome::Error(e) => assert!(e.contains("-32000") && e.contains("Rate limit")),
            other => panic!("expected error, got {other:?}"),
        }
    }

    #[test]
    fn classify_ignores_noise() {
        assert_eq!(classify_line("not json", 1), LineOutcome::Ignore);
        assert_eq!(classify_line("", 1), LineOutcome::Ignore);
    }

    fn real_bridge() -> Option<Bridge> {
        if std::env::var_os("AXIOM_SKIP_HARNESS_TESTS").is_some() {
            eprintln!("AXIOM_SKIP_HARNESS_TESTS set: skipping real-harness test");
            return None;
        }
        let root = repo_root().expect("repo root");
        let mut cfg = BridgeConfig::from_env(root.clone());
        cfg.pythonpath = Some(root.join("src"));
        cfg.timeout = Duration::from_secs(120);
        Some(Bridge::new(cfg))
    }

    /// Zero-mock end-to-end check against the real Python harness.
    #[test]
    fn real_harness_roundtrip_is_exact() {
        let Some(bridge) = real_bridge() else { return };
        let status = bridge.status();
        assert!(status.running, "harness failed to start: {:?}", status.last_error);
        assert!(status.tools.iter().any(|t| t == "math_solve"));

        let raw = bridge.call_tool("math_solve", json!({"expression": "x^2 - 5*x + 6 = 0"})).unwrap();
        let v: Value = serde_json::from_str(&raw).unwrap();
        let sc = &v["structuredContent"];
        assert_eq!(sc["guarantee"], "verified-substitution");
        assert_eq!(sc["verification"]["passed"], true);

        // 2^53 + 1 passed as a decimal string must come back digit-exact.
        let raw = bridge
            .call_tool("math_number_theory", json!({"operation": "factorint", "n": BIG}))
            .unwrap();
        assert!(raw.contains(&format!("{BIG} = 3 * 107 * 28059810762433")), "{raw}");

        // Tools not advertised by tools/list are rejected before reaching Python.
        assert!(bridge.call_tool("os_system", json!({})).unwrap_err().contains("unknown tool"));

        // The process survives across calls and can be restarted.
        assert!(bridge.restart().running);
        assert!(bridge.call_tool("math_parse", json!({"expression": "x+1"})).is_ok());
        bridge.shutdown();
    }
}
