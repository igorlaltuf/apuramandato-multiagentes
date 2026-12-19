"""Carga explícita de corpus aprovado; não usa corpus sintético em produção."""

import argparse
import json
import os
from pathlib import Path

from langchain_openai import OpenAIEmbeddings
from supabase import create_client

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.contracts import stable_id

p = argparse.ArgumentParser()
p.add_argument("corpus", type=Path)
args = p.parse_args()
load_config()
client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
embed = OpenAIEmbeddings(model="text-embedding-3-small")
docs = json.loads(args.corpus.read_text())
for doc in docs:
    if not doc.get("approved") or not doc.get("source") or not doc.get("version"):
        raise ValueError("Documento requer source, version e aprovação explícita")
rows = [
    {
        "id": stable_id([d["source"], d["version"], d["text"]]),
        "content": d["text"],
        "metadata": {
            "source": d["source"],
            "version": d["version"],
            "approved": True,
            "source_sha256": d.get("source_sha256"),
            "limitation": d.get("limitation"),
        },
        "embedding": v,
    }
    for d, v in zip(docs, embed.embed_documents([d["text"] for d in docs]), strict=True)
]
client.table("mapa_documents").upsert(rows).execute()
print({"documents": len(rows), "backend": "supabase_pgvector"})
