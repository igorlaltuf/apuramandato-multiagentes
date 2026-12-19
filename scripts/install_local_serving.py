"""Instala/inicia serviço do usuário; chave de acesso fica fora do projeto e nunca é impressa."""

import argparse
import json
import os
import secrets
import subprocess
from pathlib import Path

from dotenv import dotenv_values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["dummy", "integrated"], default="integrated")
    parser.add_argument("--start", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    config = Path.home() / ".config/mapa-fornecedores"
    config.mkdir(parents=True, exist_ok=True, mode=0o700)
    environment = config / "serve.env"
    values = dotenv_values(environment) if environment.exists() else {}
    token = values.get("MAPA_SERVE_TOKEN") or secrets.token_urlsafe(48)
    data = root / ("data/integrated" if args.mode == "integrated" else "data/runtime/serving-dummy")
    if args.mode == "integrated" and not (data / "evidence.db").is_file():
        raise ValueError("Preparar pagamentos CEAP antes de iniciar o modo integrado")
    data.mkdir(exist_ok=True, parents=True)
    lines = {
        "MAPA_SERVE_TOKEN": token,
        "MAPA_MODE": args.mode,
        "MAPA_DATA_DIR": str(data),
        "LANGSMITH_PROJECT": "mapa-local-serving",
        "LANGSMITH_TRACING": "true" if args.mode == "integrated" else "false",
    }
    descriptor = os.open(environment, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        stream.write("".join(f'{key}="{value}"\n' for key, value in lines.items()))
    environment.chmod(0o600)
    target = Path.home() / ".config/systemd/user/mapa-langserve.service"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        (root / "deployment/systemd/mapa-langserve.service").read_text().replace("@PROJECT_ROOT@", str(root))
    )
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    if args.start:
        subprocess.run(["systemctl", "--user", "restart", "mapa-langserve.service"], check=True)
    print(
        json.dumps(
            {
                "unit": str(target),
                "mode": args.mode,
                "base_url": "http://127.0.0.1:8123",
                "started": args.start,
                "token_printed": False,
                "enabled_at_login": False,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
