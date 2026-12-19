"""Instalação, testes e HTTP Streamlit pelo Devbox em cópia sem credenciais."""

import json
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

root = Path(__file__).resolve().parents[1]
records = []
with TemporaryDirectory(prefix="mapa-devbox-") as directory:
    target = Path(directory)
    for name in ["src", "comparisons", "tests", "scripts", "fixtures", ".streamlit"]:
        shutil.copytree(root / name, target / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in [
        "pyproject.toml",
        "uv.lock",
        ".python-version",
        "app.py",
        "langgraph.json",
        "devbox.json",
        "devbox.lock",
    ]:
        shutil.copy2(root / name, target / name)
    shutil.copytree(root / "data/sample", target / "data/sample")
    (target / "entregaveis").mkdir()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("OPENAI_", "LANGSMITH_", "LANGCHAIN_", "SUPABASE_", "MAPA_", "DEVBOX_"))
        and k not in {"VIRTUAL_ENV", "VENV_DIR", "UV_PROJECT_ENVIRONMENT", "UV_PYTHON", "PYTHONPATH"}
    }
    env.update(MAPA_MODE="dummy", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false")
    for command in [["devbox", "run", "setup"], ["devbox", "run", "test"], ["devbox", "run", "lint"]]:
        start = time.monotonic()
        run = subprocess.run(command, cwd=target, env=env, capture_output=True, text=True, timeout=300)
        records.append(
            {
                "command": command,
                "exit_code": run.returncode,
                "seconds": round(time.monotonic() - start, 2),
                "stdout_tail": run.stdout[-2000:],
                "stderr_tail": run.stderr[-1000:],
            }
        )
        print({"command": command, "exit_code": run.returncode}, flush=True)
        if run.returncode:
            break
    if all(r["exit_code"] == 0 for r in records):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        command = ["devbox", "run", "demo"]
        server_env = dict(
            env,
            STREAMLIT_SERVER_PORT=str(port),
            STREAMLIT_SERVER_ADDRESS="127.0.0.1",
            STREAMLIT_SERVER_HEADLESS="true",
            STREAMLIT_BROWSER_GATHER_USAGE_STATS="false",
        )
        with (target / "streamlit.log").open("w") as log:
            process = subprocess.Popen(
                command,
                cwd=target,
                env=server_env,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            healthy = False
            try:
                for _ in range(200):
                    if process.poll() is not None:
                        break
                    try:
                        with urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=1) as response:
                            healthy = response.status == 200 and response.read().strip() == b"ok"
                        if healthy:
                            break
                    except OSError:
                        time.sleep(0.2)
            finally:
                import signal

                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=10)
        records.append(
            {
                "command": command,
                "exit_code": 0 if healthy else 1,
                "http_streamlit_health": healthy,
                "log_tail": (target / "streamlit.log").read_text()[-1000:],
            }
        )
result = {
    "clean_copy": True,
    "credentials_copied": False,
    "records": records,
    "success": all(r["exit_code"] == 0 for r in records),
}
(root / "entregaveis/devbox-validacao.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2) + "\n"
)
print({"success": result["success"], "checks": len(records)})
if not result["success"]:
    raise SystemExit(1)
