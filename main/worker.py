import os
import shutil
import subprocess
import time
from pathlib import Path

from main.schema import ExecuteRequest


def run_unprivileged(request: ExecuteRequest) -> dict[str, str]:
    """
    Ensure the run is done under an unprivileged user and time its elapsed time
    """

    # Create a non-shell unprivileged user
    if (
        subprocess.run(
            ["useradd", "-m", "-s", "/bin/false", request.user.lower()],
        ).returncode
        != 0
    ):
        return {"internal_error": "unable to assign user to request"}

    start = time.perf_counter()
    results = prepare_execution(request)
    exec_time = time.perf_counter() - start
    results["elapsed"] = f"{exec_time:.4f}"

    subprocess.run(["userdel", "-r", request.user.lower()])

    return results


def prepare_execution(request: ExecuteRequest):
    """
    Set necessary system-wide preparations for the code to be isolatedly executed
    """
    env = Path(f"/tmp/venv_{request.id}_{request.user}")
    subprocess.run(["uv", "venv", str(env)], timeout=30, check=True)

    if request.requirements:
        subprocess.run(
            ["uv", "add"] + request.requirements,
            timeout=60,
            check=True,
            env={**os.environ, "VIRTUAL_ENV": str(env)},
        )

    code = env / f"{request.id}.py"
    code.write_text(request.code)

    return launch_execution(request, env, code)


def launch_execution(request: ExecuteRequest, env: Path, code: Path):
    """
    Execute the actual code and return whatever the received coded is supposed to return
    """
    interpreter = env / "bin" / "python"

    try:
        start = time.perf_counter()
        result = subprocess.run(
            [str(interpreter), str(code)],
            user=request.user.lower(),
            capture_output=True,
            timeout=600,
            text=True,
            cwd=env,
        )
        elapsed = time.perf_counter() - start

        return {
            "status": "success",
            "execution": f"{elapsed:.4f}",
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

    except subprocess.TimeoutExpired:
        return {"status": "failure", "error": "Script timed out. Maxed 10m execution"}
    except subprocess.CalledProcessError:
        return {"status": "failure", "error": "Script produced a non-zero exit status"}
    except Exception as e:
        return {"status": "failure", "error": str(e)}
    finally:
        shutil.rmtree(env, ignore_errors=True)
