"""
Docker sandbox for isolated code execution.
Falls back gracefully if Docker credentials are misconfigured.
"""
import asyncio
import json
import os
import tempfile
import subprocess
from typing import Dict, Any, Optional

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SANDBOX_TIMEOUT = int(os.getenv("SANDBOX_TIMEOUT", "30"))
SANDBOX_CPU_LIMIT = os.getenv("SANDBOX_CPU_LIMIT", "0.5")
SANDBOX_MEMORY_LIMIT = os.getenv("SANDBOX_MEMORY_LIMIT", "256m")

LANGUAGE_CONFIG = {
    "python": {
        "image": "python:3.12-alpine",
        "filename": "solution.py",
        "run_cmd": ["python", "solution.py"],
    },
    "javascript": {
        "image": "node:20-alpine",
        "filename": "solution.js",
        "run_cmd": ["node", "solution.js"],
    },
    "java": {
        "image": "openjdk:21-alpine",
        "filename": "Solution.java",
        "run_cmd": ["sh", "-c", "javac Solution.java && java Solution"],
    },
}


# ---------------------------------------------------------------------------
# Docker credential fix
# ---------------------------------------------------------------------------

def _fix_docker_credentials() -> None:
    """
    Remove the 'credsStore: desktop' entry from Docker config that causes
    'Credentials store error' on Windows when Docker Desktop is not running.
    """
    config_path = os.path.expanduser("~/.docker/config.json")
    if not os.path.exists(config_path):
        return
    try:
        with open(config_path, "r") as f:
            config = json.load(f)
        changed = False
        if config.get("credsStore") == "desktop":
            del config["credsStore"]
            changed = True
        if config.get("credStore") == "desktop":
            del config["credStore"]
            changed = True
        if changed:
            with open(config_path, "w") as f:
                json.dump(config, f, indent=2)
            print("Docker config: removed 'desktop' credsStore entry.")
    except Exception as e:
        print(f"Could not fix Docker config: {e}")


# ---------------------------------------------------------------------------
# Subprocess-based execution (no Docker SDK credential issues)
# ---------------------------------------------------------------------------

async def _run_in_docker(
    code: str,
    language: str = "python",
    stdin_input: str = "",
) -> Dict[str, Any]:
    """
    Run code in an isolated Docker container using subprocess (avoids SDK
    credential store issues). Returns stdout, stderr, exit_code, timed_out.
    """
    lang_cfg = LANGUAGE_CONFIG.get(language.lower(), LANGUAGE_CONFIG["python"])

    with tempfile.TemporaryDirectory() as tmpdir:
        code_file = os.path.join(tmpdir, lang_cfg["filename"])
        with open(code_file, "w") as f:
            f.write(code)

        cmd = [
            "docker", "run", "--rm",
            "--network", "none",          # no internet access
            "--memory", SANDBOX_MEMORY_LIMIT,
            "--cpus", SANDBOX_CPU_LIMIT,
            "--user", "nobody",
            "-v", f"{tmpdir}:/sandbox:ro",
            "-w", "/sandbox",
            lang_cfg["image"],
            *lang_cfg["run_cmd"],
        ]

        try:
            proc = await asyncio.wait_for(
                asyncio.create_subprocess_exec(
                    *cmd,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                ),
                timeout=5,  # connection timeout
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(input=stdin_input.encode() if stdin_input else None),
                timeout=SANDBOX_TIMEOUT,
            )
            return {
                "stdout": stdout.decode("utf-8", errors="replace").strip(),
                "stderr": stderr.decode("utf-8", errors="replace").strip(),
                "exit_code": proc.returncode,
                "timed_out": False,
                "error": None,
            }
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except Exception:
                pass
            return {
                "stdout": "",
                "stderr": "Execution timed out.",
                "exit_code": -1,
                "timed_out": True,
                "error": "TIMEOUT",
            }
        except FileNotFoundError:
            return {
                "stdout": "",
                "stderr": "Docker is not available on this machine.",
                "exit_code": -1,
                "timed_out": False,
                "error": "DOCKER_NOT_FOUND",
            }
        except Exception as e:
            return {
                "stdout": "",
                "stderr": str(e),
                "exit_code": -1,
                "timed_out": False,
                "error": str(e),
            }


# ---------------------------------------------------------------------------
# Fallback: direct subprocess (no Docker) for development
# ---------------------------------------------------------------------------

async def _run_direct(code: str, language: str = "python") -> Dict[str, Any]:
    """Fallback: run Python code directly in a subprocess (dev only)."""
    if language.lower() != "python":
        return {
            "stdout": "",
            "stderr": f"Direct execution only supports Python, not {language}.",
            "exit_code": -1,
            "timed_out": False,
            "error": "UNSUPPORTED_LANGUAGE",
        }

    with tempfile.NamedTemporaryFile(suffix=".py", delete=False, mode="w") as f:
        f.write(code)
        tmp_path = f.name

    try:
        proc = await asyncio.create_subprocess_exec(
            "python", tmp_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=SANDBOX_TIMEOUT
        )
        return {
            "stdout": stdout.decode().strip(),
            "stderr": stderr.decode().strip(),
            "exit_code": proc.returncode,
            "timed_out": False,
            "error": None,
        }
    except asyncio.TimeoutError:
        return {"stdout": "", "stderr": "Timed out.", "exit_code": -1, "timed_out": True, "error": "TIMEOUT"}
    except Exception as e:
        return {"stdout": "", "stderr": str(e), "exit_code": -1, "timed_out": False, "error": str(e)}
    finally:
        os.unlink(tmp_path)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class CodeSandbox:
    def __init__(self) -> None:
        _fix_docker_credentials()
        self._docker_available: Optional[bool] = None

    async def _check_docker(self) -> bool:
        if self._docker_available is not None:
            return self._docker_available
        try:
            proc = await asyncio.create_subprocess_exec(
                "docker", "info",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(proc.wait(), timeout=5)
            self._docker_available = proc.returncode == 0
        except Exception:
            self._docker_available = False
        return self._docker_available

    async def execute(
        self,
        code: str,
        language: str = "python",
        stdin_input: str = "",
        test_cases: list = None,
    ) -> Dict[str, Any]:
        """
        Execute code and optionally run against test cases.
        Returns unified result dict.
        """
        docker_ok = await self._check_docker()

        if docker_ok:
            result = await _run_in_docker(code, language, stdin_input)
        else:
            print("Warning: Docker unavailable, falling back to direct execution (dev mode).")
            result = await _run_direct(code, language)

        # Run test cases if provided
        if test_cases and not result.get("error") and not result.get("timed_out"):
            result["test_results"] = await self._run_test_cases(
                code, language, test_cases, docker_ok
            )

        return result

    async def _run_test_cases(
        self, code: str, language: str, test_cases: list, use_docker: bool
    ) -> list:
        """Run each test case and return pass/fail results."""
        results = []
        for tc in test_cases:
            stdin = tc.get("input", "")
            expected = str(tc.get("expected_output", "")).strip()

            if use_docker:
                r = await _run_in_docker(code, language, stdin)
            else:
                r = await _run_direct(code, language)

            actual = r.get("stdout", "").strip()
            results.append({
                "input": stdin,
                "expected": expected,
                "actual": actual,
                "passed": actual == expected,
                "error": r.get("stderr") if r.get("exit_code", 0) != 0 else None,
            })
        return results


sandbox = CodeSandbox()
# Alias for backward compatibility
sandbox_manager = sandbox