"""Reprodução em diretório e ambiente virtual novos, sem dados pessoais ou credenciais."""

import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

root = Path(__file__).resolve().parents[1]
records = []
with TemporaryDirectory(prefix="mapa-reproduction-") as tmp:
    target = Path(tmp)
    for name in ["src", "comparisons", "tests", "scripts", "fixtures", ".streamlit"]:
        shutil.copytree(root / name, target / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ["pyproject.toml", "uv.lock", ".python-version", "app.py", "langgraph.json"]:
        shutil.copy2(root / name, target / name)
    shutil.copytree(root / "data/sample", target / "data/sample")
    (target / "entregaveis").mkdir()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("OPENAI_", "LANGSMITH_", "LANGCHAIN_", "SUPABASE_", "MAPA_"))
    }
    env.update({"MAPA_MODE": "dummy", "LANGSMITH_TRACING": "false"})
    commands = [
        ["uv", "sync", "--frozen"],
        ["uv", "run", "mapa", "setup"],
        [
            "uv",
            "run",
            "mapa",
            "investigate",
            "Mapeie fornecedores",
            "--deputy",
            "101",
            "--thread",
            "clean-install",
        ],
        ["uv", "run", "pytest", "-q"],
    ]
    for command in commands:
        start = perf_counter()
        run = subprocess.run(command, cwd=target, env=env, text=True, capture_output=True, timeout=180)
        records.append(
            {
                "command": command,
                "exit_code": run.returncode,
                "seconds": perf_counter() - start,
                "stdout_tail": run.stdout[-2000:],
                "stderr_tail": run.stderr[-1000:],
            }
        )
        if run.returncode:
            break
Path("entregaveis/reproducao-limpa.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
print({"commands": len(records), "success": all(r["exit_code"] == 0 for r in records)})
if any(r["exit_code"] for r in records):
    raise SystemExit(1)
