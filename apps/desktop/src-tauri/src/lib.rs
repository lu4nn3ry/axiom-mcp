//! AXIOM Desktop — Tauri v2 shell around the AXIOM Harness (ADR-0034).
//!
//! The webview talks only to the three commands below; all mathematics is
//! performed by the persistent Python harness managed by [`bridge::Bridge`].

pub mod bridge;

use std::sync::Arc;

use bridge::{Bridge, BridgeConfig, EngineStatus};
use serde_json::Value;
use tauri::{Manager, RunEvent};

type SharedBridge = Arc<Bridge>;

async fn blocking<T: Send + 'static>(f: impl FnOnce() -> T + Send + 'static) -> Result<T, String> {
    tauri::async_runtime::spawn_blocking(f).await.map_err(|e| e.to_string())
}

/// Call an AXIOM MCP tool. Returns the raw `tools/call` result as JSON text
/// so the frontend can decode it without losing integer precision.
#[tauri::command]
async fn axiom_call(
    bridge: tauri::State<'_, SharedBridge>,
    tool: String,
    arguments: Value,
) -> Result<String, String> {
    let b = Arc::clone(&bridge);
    blocking(move || b.call_tool(&tool, arguments)).await?
}

#[tauri::command]
async fn axiom_status(bridge: tauri::State<'_, SharedBridge>) -> Result<EngineStatus, String> {
    let b = Arc::clone(&bridge);
    blocking(move || b.status()).await
}

#[tauri::command]
async fn axiom_restart(bridge: tauri::State<'_, SharedBridge>) -> Result<EngineStatus, String> {
    let b = Arc::clone(&bridge);
    blocking(move || b.restart()).await
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .setup(|app| {
            // Dev builds run inside the monorepo; release builds use a
            // per-user workspace so the harness file sandbox has a stable root.
            let workspace = bridge::repo_root()
                .filter(|_| cfg!(debug_assertions))
                .or_else(|| {
                    let dir = app.path().app_data_dir().ok()?.join("workspace");
                    std::fs::create_dir_all(&dir).ok()?;
                    Some(dir)
                })
                .unwrap_or_else(std::env::temp_dir);
            app.manage::<SharedBridge>(Arc::new(Bridge::new(BridgeConfig::from_env(workspace))));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![axiom_call, axiom_status, axiom_restart])
        .build(tauri::generate_context!())
        .expect("error while building AXIOM Desktop");

    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            if let Some(b) = handle.try_state::<SharedBridge>() {
                b.shutdown();
            }
        }
    });
}
