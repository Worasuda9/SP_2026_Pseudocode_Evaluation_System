"""Run regenerated Python code in a Docker container with resource limits.

Docker must already be installed and running. Student code never runs in the
Streamlit process or directly from an uploaded ZIP.
"""
from __future__ import annotations

import shutil
import subprocess
import json


_CONTAINER_RUNNER = r'''
import json
from pathlib import Path
import tempfile
import subprocess
import sys

payload = json.loads(sys.stdin.read())
try:
    with tempfile.TemporaryDirectory(dir="/tmp") as temp_dir:
        workdir = Path(temp_dir)
        for relative_name, content in payload.get("files", {}).items():
            relative_path = Path(relative_name)
            if relative_path.is_absolute() or ".." in relative_path.parts:
                raise ValueError("Unsafe fixture file path.")
            fixture_path = workdir / relative_path
            fixture_path.parent.mkdir(parents=True, exist_ok=True)
            fixture_path.write_text(content, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-I", "-c", payload["code"]],
            input=payload.get("input", ""), capture_output=True, text=True,
            timeout=float(payload.get("timeout", 3)), encoding="utf-8", errors="replace",
            cwd=str(workdir),
        )
    response = {
        "status": "completed" if result.returncode == 0 else "runtime_error",
        "stdout": result.stdout,
        "stderr": result.stderr,
    }
    if result.returncode != 0:
        error = result.stderr or f"Program exited with code {result.returncode}"
        if "not enough values to unpack" in error.lower():
            error += "\nHint: This code expects more input values than the test case supplied. Check the input format and number of values read."
        response["error"] = error[-3000:]
except subprocess.TimeoutExpired as exc:
    stdout = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
    response = {"status": "timeout", "stdout": stdout,
                "error": f"Student code exceeded {payload.get('timeout', 3)} seconds."}
print(json.dumps(response))
'''

# Build this image once with: docker build -t pseudocode-test-runner:py312-numpy .
_TEST_IMAGE = "pseudocode-test-runner:py312-numpy"


def run_python(code: str, stdin: str, timeout: int = 10, files: dict[str, str] | None = None) -> dict:
    docker = shutil.which("docker")
    if not docker:
        return {"status": "infrastructure_error", "error": "Docker is not installed or not available on PATH."}
    command = [
        docker, "run", "--pull=never", "--rm", "-i", "--network", "none", "--memory", "128m",
        "--cpus", "0.5", "--pids-limit", "32", "--read-only", "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=32m", "--user", "65534:65534", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", _TEST_IMAGE, "python", "-I", "-c", _CONTAINER_RUNNER,
    ]
    try:
        payload = json.dumps({"code": code, "input": stdin, "timeout": timeout,
                              "files": files or {}})
        # The outer deadline covers Docker startup. The student process has its
        # own deadline inside the container, so startup delays are not student timeouts.
        proc = subprocess.run(command, input=payload, capture_output=True, text=True,
                              timeout=max(timeout + 20, 30), encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"status": "infrastructure_error", "error": "Docker did not finish starting the test container within 30 seconds."}
    except OSError as exc:
        return {"status": "infrastructure_error", "error": str(exc)}
    if proc.returncode:
        error = proc.stderr or f"Docker exited with code {proc.returncode}"
        lower_error = error.lower()
        if "no such image" in lower_error or "image not known" in lower_error or "pull access denied" in lower_error:
            return {"status": "infrastructure_error",
                    "error": "Required test image is not available locally. From the project folder, connect to the internet and run: docker build -t pseudocode-test-runner:py312-numpy ."}
        if "error during connect" in lower_error or "access is denied" in lower_error or "cannot connect to the docker daemon" in lower_error:
            return {"status": "infrastructure_error",
                    "error": "Cannot access the Docker engine. Start Docker Desktop and check that this Windows user has permission to use it."}
        return {"status": "infrastructure_error", "error": error[-3000:]}
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"status": "infrastructure_error", "error": "The test container returned no readable result."}
    if result.get("status") not in {"completed", "runtime_error", "timeout"}:
        return {"status": "infrastructure_error", "error": "The test container returned an unknown status."}
    return result
