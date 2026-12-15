"""BwrapSandbox: isolamento de processos para engines externos (v0.3.1).

Usa Bubblewrap (bwrap) quando disponível para executar Lean 4, SageMath,
Julia e Z3 em um namespace isolado com limites de memória, CPU e sistema de
arquivos restrito. Se bwrap não estiver instalado, executa diretamente com
aviso (fallback não isolado).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from typing import Any


class SandboxError(Exception):
    """Erro de sandbox (bwrap não disponível, falha de isolamento, etc.)."""


class BwrapSandbox:
    """Wrapper para execução de comandos em sandbox Bubblewrap."""

    def __init__(
        self,
        memory_limit_mb: int = 2048,
        timeout_seconds: int = 300,
        read_only_paths: list[str] | None = None,
        write_paths: list[str] | None = None,
    ) -> None:
        self.memory_limit_mb = memory_limit_mb
        self.timeout_seconds = timeout_seconds
        self.read_only_paths = read_only_paths or ["/usr", "/lib", "/lib64", "/bin", "/sbin"]
        self.write_paths = write_paths or []
        self.bwrap_available = shutil.which("bwrap") is not None

    def available(self) -> bool:
        return self.bwrap_available

    def run(
        self,
        cmd: list[str],
        env: dict[str, str] | None = None,
        cwd: str | None = None,
    ) -> subprocess.CompletedProcess:
        """Executa cmd em sandbox ou diretamente se bwrap não estiver disponível."""
        if self.bwrap_available:
            return self._run_bwrap(cmd, env=env, cwd=cwd)
        # Fallback: execução direta (não isolada)
        return subprocess.run(
            cmd,
            env=env,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=self.timeout_seconds,
        )

    def _run_bwrap(
        self,
        cmd: list[str],
        env: dict[str, str] | None = None,
        cwd: str | None = None,
    ) -> subprocess.CompletedProcess:
        """Constrói e executa o comando bwrap."""
        scratch_dir = tempfile.mkdtemp(prefix="axiom-bwrap-")
        try:
            bwrap_cmd = [
                "bwrap",
                "--unshare-pid",
                "--unshare-net",
                "--die-with-parent",
                "--proc", "/proc",
                "--dev", "/dev",
                "--ro-bind-try", "/usr", "/usr",
                "--ro-bind-try", "/lib", "/lib",
                "--ro-bind-try", "/lib64", "/lib64",
                "--ro-bind-try", "/bin", "/bin",
                "--ro-bind-try", "/sbin", "/sbin",
                "--bind", scratch_dir, scratch_dir,
                "--chdir", cwd or scratch_dir,
                "--setenv", "HOME", scratch_dir,
                "--setenv", "TMPDIR", scratch_dir,
                "--unshare-ipc",
            ]

            # Limitações de memória via cgroups (se disponível)
            # Nota: bwrap não limita memória diretamente; usamos ulimit como fallback
            bwrap_cmd += ["--", "bash", "-c", f"ulimit -v $(( {self.memory_limit_mb} * 1024 )) && {' '.join(cmd)}"]

            merged_env = dict(os.environ)
            if env:
                merged_env.update(env)
            # Sanitiza tokens sensíveis do ambiente
            for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "GITHUB_TOKEN", "API_KEY"):
                merged_env.pop(key, None)

            return subprocess.run(
                bwrap_cmd,
                env=merged_env,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise SandboxError(f"Comando excedeu timeout de {self.timeout_seconds}s") from exc
        except FileNotFoundError:
            raise SandboxError("bwrap não encontrado no PATH") from None
        finally:
            # Limpeza best-effort do scratch dir
            try:
                import shutil as _shutil

                _shutil.rmtree(scratch_dir, ignore_errors=True)
            except Exception:
                pass

    def run_lean(
        self,
        lean_args: list[str],
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess:
        """Executa o Lean 4 em sandbox."""
        return self.run(["lean"] + lean_args, env=env)
