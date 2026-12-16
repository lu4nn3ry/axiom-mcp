"""Agent onboarding (``axiom setup``) and diagnostics (``axiom doctor``).

Inspired by ``npx rea-agents setup`` in REA:

* ``axiom doctor`` checks the host environment, registered engines, optional
  scientific/formal toolchains, and runs a live verification self-test.
* ``axiom setup`` generates or installs the AXIOM MCP server entry for popular
  MCP clients (Google Antigravity, Claude Code, Cursor, Gemini CLI, Codex) with
  automatic backup of any existing configuration file.
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from axiom.core import Axiom
from axiom.mcp_server import TOOL_DEFINITIONS


def mcp_server_entry(python_executable: str | None = None) -> dict[str, Any]:
    """Return the standard MCP server entry for AXIOM."""
    exe = python_executable or sys.executable
    return {
        "command": exe,
        "args": ["-m", "axiom.mcp_server"],
    }


def client_config_paths(home: Path | None = None) -> dict[str, Path]:
    """Return default MCP configuration file paths for supported AI agents."""
    base = home or Path.home()
    return {
        "antigravity": base / ".gemini" / "config" / "mcp_config.json",
        "agy": base / ".gemini" / "config" / "mcp_config.json",
        "claude-code": base / ".claude.json",
        "cursor": base / ".cursor" / "mcp.json",
        "gemini": base / ".gemini" / "settings.json",
        "codex": base / ".codex" / "config.toml",
    }


def _format_codex_toml_section(server_cfg: dict[str, Any]) -> str:
    """Format the ``[mcp_servers.axiom]`` TOML table for OpenAI Codex ``config.toml``."""
    cmd_escaped = json.dumps(str(server_cfg["command"]))
    args_escaped = ", ".join(json.dumps(str(a)) for a in server_cfg.get("args", []))
    return "\n".join(
        [
            "[mcp_servers.axiom]",
            f"command = {cmd_escaped}",
            f"args = [{args_escaped}]",
            "",
        ]
    )


def _upsert_codex_toml(existing_text: str, server_cfg: dict[str, Any]) -> str:
    """Insert or replace ``[mcp_servers.axiom]`` inside a TOML configuration string."""
    import re

    block = _format_codex_toml_section(server_cfg)
    pattern = re.compile(
        r"(?ms)^\[mcp_servers\.axiom\]\s*\n(?:^(?!\[).*?\n)*"
    )
    if pattern.search(existing_text):
        updated = pattern.sub(block, existing_text)
        return updated if updated.endswith("\n") else updated + "\n"
    trimmed = existing_text.rstrip()
    if not trimmed:
        return block
    return f"{trimmed}\n\n{block}"


def configure_clients(
    *,
    clients: list[str] | None = None,
    apply: bool = False,
    home: Path | None = None,
    python_executable: str | None = None,
) -> dict[str, Any]:
    """Inspect or update MCP client config files with the ``axiom`` server."""
    paths = client_config_paths(home=home)
    selected = (
        list(paths.keys())
        if not clients or "all" in clients
        else [c.lower().strip() for c in clients]
    )
    server_cfg = mcp_server_entry(python_executable=python_executable)
    actions: list[dict[str, Any]] = []

    for name in selected:
        if name not in paths:
            actions.append(
                {
                    "client": name,
                    "status": "unsupported",
                    "detail": f"unknown client '{name}' (supported: {', '.join(paths)})",
                }
            )
            continue

        cfg_path = paths[name]
        existing_exists = cfg_path.exists()
        backup_path: str | None = None

        if not apply:
            entry_info: dict[str, Any] = {
                "client": name,
                "config_path": str(cfg_path),
                "exists": existing_exists,
                "status": "dry-run",
                "proposed_mcpServers_axiom": server_cfg,
            }
            if name == "codex":
                entry_info["cli_command"] = (
                    f'codex mcp add axiom -- "{server_cfg["command"]}" '
                    + " ".join(server_cfg["args"])
                )
            actions.append(entry_info)
            continue

        if name == "codex":
            raw_toml = ""
            if existing_exists:
                raw_toml = cfg_path.read_text(encoding="utf-8")
                bak = cfg_path.with_suffix(cfg_path.suffix + ".axiom.bak")
                shutil.copy2(cfg_path, bak)
                backup_path = str(bak)
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            new_toml = _upsert_codex_toml(raw_toml, server_cfg)
            cfg_path.write_text(new_toml, encoding="utf-8")
            actions.append(
                {
                    "client": name,
                    "config_path": str(cfg_path),
                    "backup_path": backup_path,
                    "status": "configured",
                    "format": "toml",
                    "mcp_servers_axiom": server_cfg,
                }
            )
            continue

        data: dict[str, Any] = {}
        if existing_exists:
            try:
                raw_text = cfg_path.read_text(encoding="utf-8")
                if raw_text.strip():
                    data = json.loads(raw_text)
            except Exception as exc:
                actions.append(
                    {
                        "client": name,
                        "config_path": str(cfg_path),
                        "status": "error",
                        "detail": f"failed to parse existing JSON config: {exc}",
                    }
                )
                continue
            bak = cfg_path.with_suffix(cfg_path.suffix + ".axiom.bak")
            shutil.copy2(cfg_path, bak)
            backup_path = str(bak)

        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        mcp_servers = data.setdefault("mcpServers", {})
        mcp_servers["axiom"] = server_cfg
        cfg_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        actions.append(
            {
                "client": name,
                "config_path": str(cfg_path),
                "backup_path": backup_path,
                "status": "configured",
                "format": "json",
                "mcpServers_axiom": server_cfg,
            }
        )

    return {
        "applied": apply,
        "mcp_server": {"axiom": server_cfg},
        "clients": actions,
    }


def _pkg_version(pkg: str) -> str | None:
    try:
        return importlib.metadata.version(pkg)
    except importlib.metadata.PackageNotFoundError:
        return None


def run_doctor(axiom: Axiom | None = None) -> dict[str, Any]:
    """Run environment, engine, and verification self-tests."""
    ax = axiom or Axiom()

    packages = {
        pkg: _pkg_version(pkg)
        for pkg in ("sympy", "mpmath", "scipy", "matplotlib", "mcp", "pytest")
    }
    binaries = {
        bin_name: shutil.which(bin_name)
        for bin_name in ("lean", "lake", "sage", "julia")
    }

    # Respect AXIOM_LEAN_BIN and AXIOM_LAKE_BIN environment variables or engine settings
    env_lean = os.environ.get("AXIOM_LEAN_BIN")
    if env_lean and Path(env_lean).exists():
        binaries["lean"] = env_lean
    elif ax:
        try:
            lean_eng = ax.registry.get("lean")
            if getattr(lean_eng, "lean_bin", None):
                binaries["lean"] = str(lean_eng.lean_bin)
        except Exception:
            pass

    env_lake = os.environ.get("AXIOM_LAKE_BIN")
    if env_lake and Path(env_lake).exists():
        binaries["lake"] = env_lake
    elif ax:
        try:
            lean_eng = ax.registry.get("lean")
            if getattr(lean_eng, "lake_bin", None):
                binaries["lake"] = str(lean_eng.lake_bin)
        except Exception:
            pass

    # Also check ~/.elan/bin for lean/lake
    elan_bin = Path.home() / ".elan" / "bin"
    for b in ("lean", "lake"):
        if not binaries[b]:
            for cand in (elan_bin / b, elan_bin / f"{b}.exe"):
                if cand.exists():
                    binaries[b] = str(cand)
                    break

    # Also check LOCALAPPDATA/Programs for Julia on Windows
    if not binaries.get("julia"):
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            programs = Path(local_app_data) / "Programs"
            if programs.exists():
                for p in sorted(programs.glob("Julia*/bin/julia.exe"), reverse=True):
                    if p.exists():
                        binaries["julia"] = str(p)
                        break

    toolchain_versions: dict[str, str | None] = {}
    for name, bin_path in binaries.items():
        if not bin_path:
            continue
        try:
            proc = subprocess.run(
                [bin_path, "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                check=False,
            )
            fl = (proc.stdout or "").splitlines()
            toolchain_versions[name] = fl[0].strip() if fl else None
        except Exception:
            toolchain_versions[name] = None

    engines_info = []
    for info in ax.registry.list_engines():
        if isinstance(info, dict):
            engines_info.append(
                {
                    "name": info.get("name"),
                    "version": info.get("version"),
                    "capabilities": list(info.get("capabilities", [])),
                    "available": info.get("available"),
                }
            )
        else:
            engines_info.append(
                {
                    "name": getattr(info, "name", None),
                    "version": getattr(info, "version", None),
                    "capabilities": list(getattr(info, "capabilities", [])),
                }
            )

    # Live verification self-checks
    checks = {
        "algebra_solve": ax.solve("x^2 - 5*x + 6 = 0").verified,
        "calculus_integrate": ax.integrate("sin(x)^2", variable="x").verified,
        "linear_algebra_eigen": ax.matrix("[[2, 0], [0, 3]]", operation="eigen").verified,
        "ode_dsolve": ax.ode("diff(y(x), x) - y(x) = 0").verified,
        "number_theory_factorint": ax.number_theory("factorint", n=360).verified,
        "tensor_levi_civita": ax.tensor("polar").verified,
        "mathlib_search": ax.search_mathlib("binomial square").verified,
    }
    all_passed = all(checks.values())

    # Discover available agent skills
    skills_list: list[dict[str, str]] = []
    repo_roots = [Path(__file__).resolve().parents[2], Path.cwd()]
    for root in repo_roots:
        s_dir = root / "skills"
        if s_dir.exists() and s_dir.is_dir():
            for skill_md in sorted(s_dir.glob("**/SKILL.md")):
                try:
                    text = skill_md.read_text(encoding="utf-8")
                    name = skill_md.parent.name
                    desc = ""
                    if text.startswith("---"):
                        parts = text.split("---", 2)
                        if len(parts) >= 3:
                            for line in parts[1].splitlines():
                                if line.startswith("name:"):
                                    name = line.split(":", 1)[1].strip()
                                elif line.startswith("description:"):
                                    desc = line.split(":", 1)[1].strip()
                    rel_path = str(skill_md.relative_to(root)).replace("\\", "/")
                    skills_list.append({
                        "name": name,
                        "path": rel_path,
                        "description": desc,
                    })
                except Exception:
                    pass
            if skills_list:
                break

    return {
        "ok": all_passed,
        "python": sys.version.split()[0],
        "mcp_tools_count": len(TOOL_DEFINITIONS),
        "skills_count": len(skills_list),
        "skills": skills_list,
        "packages": packages,
        "external_toolchains": binaries,
        "toolchain_versions": toolchain_versions,
        "engines": engines_info,
        "self_tests": checks,
    }

