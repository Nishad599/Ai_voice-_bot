"""
Docker sandbox for isolated code execution.
Falls back gracefully if Docker credentials are misconfigured.
"""
from app.interviews import coding_challenge_generator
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
    "cpp": {
        "image": "gcc:13-alpine",
        "filename": "solution.cpp",
        "run_cmd": ["sh", "-c", "g++ -o solution solution.cpp && ./solution"],
    },
    "c": {
        "image": "gcc:13-alpine",
        "filename": "solution.c",
        "run_cmd": ["sh", "-c", "gcc -o solution solution.c && ./solution"],
    },
    "sql": {
        "image": "python:3.12-alpine",
        "filename": "solution.sql",
        "run_cmd": ["sh", "-c", "pip install -q sqlite3 2>/dev/null; python -c \"import sqlite3; conn=sqlite3.connect(':memory:'); c=conn.cursor(); [c.execute(s.strip()) for s in open('solution.sql').read().split(';') if s.strip()]; [print(r) for r in c.fetchall()]\""],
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
    lang_cfg = LANGUAGE_CONFIG.get(language.lower(), LANGUAGE_CONFIG["python"])
    
    # On Windows, volume mounts are unreliable.
    # Instead, pipe code via stdin using a shell one-liner.
    if language.lower() == "python":
        # Write code to a temp file inside the container via stdin
        full_input = code + "\n###STDIN###\n" + stdin_input
        
        cmd = [
            "docker", "run", "--rm", "-i",
            "--network", "none",
            "--memory", SANDBOX_MEMORY_LIMIT,
            "--cpus", SANDBOX_CPU_LIMIT,
            "python:3.12-alpine",
            "python", "-c",
            """
import sys
data = sys.stdin.read()
parts = data.split('\\n###STDIN###\\n', 1)
code = parts[0]
stdin_data = parts[1] if len(parts) > 1 else ''
import io, sys
sys.stdin = io.StringIO(stdin_data)
exec(compile(code, '<solution>', 'exec'))
"""
        ]
    else:
        # Fallback for other languages
        return await _run_direct(code, language, stdin_input)

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        full_input_bytes = full_input.encode()
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(input=full_input_bytes),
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

# Maps language to (file extension, compile command template, run command template)
# {tmp} is replaced with the temp file path, {out} with output binary path
_DIRECT_LANG_MAP = {
    "python": {
        "ext": ".py",
        "compile": None,
        "run": ["python", "{tmp}"],
    },
    "javascript": {
        "ext": ".js",
        "compile": None,
        "run": ["node", "{tmp}"],
    },
    "java": {
        "ext": ".java",
        "compile": ["javac", "{tmp}"],
        "run": ["java", "-cp", "{dir}", "{classname}"],
    },
    "cpp": {
        "ext": ".cpp",
        "compile": ["g++", "-o", "{out}", "{tmp}"],
        "run": ["{out}"],
    },
    "c": {
        "ext": ".c",
        "compile": ["gcc", "-o", "{out}", "{tmp}"],
        "run": ["{out}"],
    },
    "sql": {
        "ext": ".sql",
        "compile": None,
        "run": None,  # special-cased below
    },
}


async def _run_direct(code: str, language: str = "python", stdin_input: str = "") -> Dict[str, Any]:
    """Fallback: run code directly in a subprocess (dev mode, no Docker)."""
    lang = language.lower()
    cfg = _DIRECT_LANG_MAP.get(lang)
    if not cfg:
        return {
            "stdout": "",
            "stderr": f"Direct execution does not support {language}.",
            "exit_code": -1,
            "timed_out": False,
            "error": "UNSUPPORTED_LANGUAGE",
        }

    # SQL special case: use sqlite3 in-process
    if lang == "sql":
        full_sql = f"{stdin_input}\n{code}" if stdin_input else code
        return await _run_sql_direct(full_sql)

    tmpdir = tempfile.mkdtemp()
    # Java requires filename == classname, default to Solution
    if lang == "java":
        filename = "Solution.java"
    else:
        filename = f"solution{cfg['ext']}"
    tmp_path = os.path.join(tmpdir, filename)
    out_path = os.path.join(tmpdir, "solution")

    with open(tmp_path, "w") as f:
        f.write(code)

    try:
        # Compile step if needed
        if cfg["compile"]:
            compile_cmd = [c.replace("{tmp}", tmp_path).replace("{out}", out_path) for c in cfg["compile"]]
            comp = await asyncio.create_subprocess_exec(
                *compile_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            c_out, c_err = await asyncio.wait_for(comp.communicate(), timeout=SANDBOX_TIMEOUT)
            if comp.returncode != 0:
                return {
                    "stdout": c_out.decode().strip(),
                    "stderr": c_err.decode().strip(),
                    "exit_code": comp.returncode,
                    "timed_out": False,
                    "error": "COMPILATION_ERROR",
                }

        # Run step
        run_cmd = []
        run_cfg = cfg.get("run") or []
        for c in run_cfg:
            c = c.replace("{tmp}", tmp_path).replace("{out}", out_path)
            c = c.replace("{dir}", tmpdir).replace("{classname}", "Solution")
            run_cmd.append(c)

        proc = await asyncio.create_subprocess_exec(
            *run_cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdin_bytes = stdin_input.encode() if stdin_input else None
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(input=stdin_bytes), timeout=SANDBOX_TIMEOUT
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
    except FileNotFoundError as e:
        return {"stdout": "", "stderr": f"Compiler/runtime not found: {e}", "exit_code": -1, "timed_out": False, "error": "RUNTIME_NOT_FOUND"}
    except Exception as e:
        return {"stdout": "", "stderr": str(e), "exit_code": -1, "timed_out": False, "error": str(e)}
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)


async def _run_sql_direct(code: str) -> Dict[str, Any]:
    """Run SQL statements against an in-memory SQLite database."""
    import sqlite3
    try:
        conn = sqlite3.connect(":memory:")
        cursor = conn.cursor()
        statements = [s.strip() for s in code.split(";") if s.strip()]
        output_lines = []
        for stmt in statements:
            cursor.execute(stmt)
            if stmt.upper().startswith("SELECT") or stmt.upper().startswith("WITH"):
                rows = cursor.fetchall()
                cols = [d[0] for d in cursor.description] if cursor.description else []
                if cols:
                    output_lines.append("\t".join(cols))
                for row in rows:
                    output_lines.append("\t".join(str(v) for v in row))
        conn.commit()
        conn.close()
        return {
            "stdout": "\n".join(output_lines),
            "stderr": "",
            "exit_code": 0,
            "timed_out": False,
            "error": None,
        }
    except Exception as e:
        return {
            "stdout": "",
            "stderr": str(e),
            "exit_code": 1,
            "timed_out": False,
            "error": str(e),
        }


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
                "docker", "ps",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(proc.wait(), timeout=10)
            self._docker_available = proc.returncode == 0
        except Exception:
            self._docker_available = False
        return self._docker_available

    async def execute(
        self,
        code: str,
        language: str = "python",
        stdin_input: str = "",
        test_cases: Optional[list] = None,
    ) -> Dict[str, Any]:
        """
        Execute code and optionally run against test cases.
        Returns unified result dict.
        """
        docker_ok = True  # Force Docker on Windows
        print(f"DEBUG docker_ok={docker_ok}")

        if docker_ok:
            result = await _run_in_docker(code, language, stdin_input)
        else:
            print("Warning: Docker unavailable, falling back to direct execution (dev mode).")
            result = await _run_direct(code, language, stdin_input=stdin_input)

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
                r = await _run_direct(code, language, stdin_input=stdin)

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