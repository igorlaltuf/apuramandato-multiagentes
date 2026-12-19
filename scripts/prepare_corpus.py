"""Reutiliza corpus do projeto anterior sem atribuir vigência histórica não comprovada."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("norm", type=Path)
p.add_argument("--output", type=Path, default=Path("data/corpus/normas.json"))
a = p.parse_args()
text = a.norm.read_text()
digest = sha256(a.norm.read_bytes()).hexdigest()
source_match = re.search(r"Fonte: (https?://\S+)", text)
if not source_match:
    raise ValueError("Corpus normativo deve identificar fonte pública")
paragraphs = text.split("\n\n")
chunks = []
current = ""
for paragraph in paragraphs:
    if current and len(current) + len(paragraph) > 1600:
        chunks.append(current)
        current = current[-150:]
    current += "\n\n" + paragraph
if current:
    chunks.append(current)
docs = [
    {
        "id": f"{digest}:{i}",
        "source": source_match.group(1),
        "version": "snapshot-2026-11-07",
        "text": chunk.strip(),
        "approved": True,
        "source_sha256": digest,
        "limitation": "Snapshot consolidado em 2026; verificar redação aplicável ao período da despesa.",
    }
    for i, chunk in enumerate(chunks)
]
a.output.parent.mkdir(parents=True, exist_ok=True)
a.output.write_text(json.dumps(docs, ensure_ascii=False, indent=2))
print({"documents": len(docs), "source_hash": digest, "status": "corpus_prepared_not_indexed"})
