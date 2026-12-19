"""Pacote acadêmico sem segredos, bancos pessoais, caches ou ambientes virtuais."""

import json
import zipfile
from hashlib import sha256
from pathlib import Path

root = Path(__file__).resolve().parents[1]
local_only = {
    "docs/CONTINUACAO.md",
    "scripts/build_presentation_script.py",
    "scripts/templates/presentation_script.html",
}


def include_in_delivery(path):
    relative = path.relative_to(root).as_posix()
    return (
        relative not in local_only
        and not (relative.startswith("docs/roteiro") and relative.endswith(".md"))
        and not relative.startswith("entregaveis/guia-didatico/roteiro-")
    )


files = []
for directory in [
    "src",
    "comparisons",
    "scripts",
    "tests",
    "fixtures",
    "notebooks",
    "docs",
    "migrations",
    "deployment",
    "data/sample",
    "data/corpus",
    "data/manifests",
]:
    files.extend(
        p
        for p in (root / directory).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.name != "CONTINUACAO.md"
    )
for name in [
    "README.md",
    "PLANO_DE_IMPLEMENTACAO.md",
    "PROPOSTA_DO_PROJETO.md",
    "REQUISITOS_DO_TRABALHO.md",
    "pyproject.toml",
    "uv.lock",
    "devbox.json",
    "devbox.lock",
    ".gitignore",
    "requirements.lock",
    ".python-version",
    ".env.example",
    ".streamlit/config.toml",
    "langgraph.json",
    "Dockerfile",
    ".dockerignore",
    "app.py",
]:
    files.append(root / name)
files.extend(
    p
    for p in (root / "entregaveis").rglob("*")
    if p.is_file()
    and p.name != "pacote-manifest.json"
    and p.suffix in {".json", ".jsonl", ".xml", ".pdf", ".png", ".md", ".csv", ".html", ".yaml", ".dot"}
)
archive = root / "entregaveis/mapa-fornecedores-camara.zip"
files = [path for path in files if include_in_delivery(path)]
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
    for path in sorted(set(files)):
        z.write(path, path.relative_to(root))
manifest = {
    "archive": archive.name,
    "sha256": sha256(archive.read_bytes()).hexdigest(),
    "files": len(set(files)),
    "bytes": archive.stat().st_size,
    "status": "implementation_with_external_evidence_pending",
}
(root / "entregaveis/pacote-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
print(manifest)
