"""Verifica configuração renderizada e bloqueios reais sem publicar ou copiar segredos."""

import argparse
import json
import subprocess
from pathlib import Path

import yaml

from mapa_fornecedores.contracts import now


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--helm", default="data/runtime/deployment/linux-amd64/helm")
    parser.add_argument("--chart", default="data/runtime/deployment/langgraph-cloud-0.4.1.tgz")
    args = parser.parse_args()
    checks = []
    for command in [
        [args.helm, "lint", args.chart, "-f", "deployment/values.yaml"],
        [
            args.helm,
            "template",
            "mapa",
            args.chart,
            "-f",
            "deployment/values.yaml",
            "--post-renderer",
            str(Path(".venv/bin/python").absolute()),
            "--post-renderer-args",
            str(Path("deployment/post_render.py").absolute()),
        ],
    ]:
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        checks.append({"command": command, "exit_code": result.returncode, "message": result.stderr[:500]})
        if result.returncode:
            raise RuntimeError(result.stderr)
    resources = [r for r in yaml.safe_load_all(result.stdout) if r]
    deployment = next(r for r in resources if r["kind"] == "Deployment")
    spec = deployment["spec"]
    assert spec["replicas"] == 1 and spec["strategy"]["type"] == "Recreate"
    assert not any(r["kind"] == "StatefulSet" for r in resources)
    container = spec["template"]["spec"]["containers"][0]
    env = {e["name"]: e for e in container["env"]}
    assert env["MAPA_MODE"]["value"] == "integrated"
    assert env["LANGGRAPH_AUTH_TYPE"]["value"] == "langsmith"
    assert any(v["mountPath"] == "/var/lib/mapa" for v in container["volumeMounts"])
    assert all(r["spec"]["type"] == "ClusterIP" for r in resources if r["kind"] == "Service")
    output = Path("entregaveis/deployment")
    output.mkdir(exist_ok=True)
    (output / "rendered.yaml").write_text(result.stdout)
    docker = subprocess.run(
        ["docker", "info", "--format", "{{.ServerVersion}}"], capture_output=True, text=True, timeout=20
    )
    report = {
        "checked_at": now(),
        "status": "static_validation_passed_runtime_blocked",
        "static_checks": checks,
        "resources": [{"kind": r["kind"], "name": r["metadata"]["name"]} for r in resources],
        "docker_exit": docker.returncode,
        "docker_error": docker.stderr.splitlines()[0][:400] if docker.stderr else None,
        "cloud_preflight": json.loads(Path("entregaveis/preflight-cloud-deployment.json").read_text()),
        "placeholders_remaining": [
            "image registry/tag",
            "workspace ID",
            "existing Secrets",
            "PVC data restore",
        ],
        "production_deployed": False,
        "production_incident_observed": False,
    }
    (output / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print({k: report[k] for k in ["status", "docker_exit", "production_deployed"]})


if __name__ == "__main__":
    main()
