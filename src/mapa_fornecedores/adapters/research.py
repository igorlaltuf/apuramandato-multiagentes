import json
import os

import httpx

from mapa_fornecedores.adapters.public_sources import GROUPS, PublicSources
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.contracts import Scope, now, stable_id
from mapa_fornecedores.domain.identity import normalize_cnpj
from mapa_fornecedores.domain.payments import make_evidence
from mapa_fornecedores.settings import Settings


class Research:
    def __init__(self, settings: Settings, store: Store):
        self.settings, self.store = settings, store

    def company(self, cnpj: str) -> dict:
        cnpj = normalize_cnpj(cnpj)
        if self.settings.mode == "dummy":
            data = json.loads((self.settings.sample_dir / "companies.json").read_text()).get(cnpj)
            source = "Cadastro sintético — demonstração"
        else:
            source = "BrasilAPI / Minha Receita — cadastro consultado no presente"
            try:
                with httpx.Client(timeout=15) as client:
                    response = client.get(f"https://brasilapi.com.br/api/cnpj/v1/{cnpj}")
                    response.raise_for_status()
                    data = response.json()
                if normalize_cnpj(str(data.get("cnpj", ""))) != cnpj:
                    raise ValueError("Cadastro devolvido não corresponde ao CNPJ solicitado")
            except (httpx.HTTPError, ValueError) as exc:
                return {
                    "status": "unavailable",
                    "cnpj": cnpj,
                    "source": source,
                    "error_type": type(exc).__name__,
                    "reason": "Consulta cadastral não confirmada",
                }
        if not data:
            return {
                "status": "unavailable",
                "cnpj": cnpj,
                "source": source,
                "reason": "Cadastro ausente na fixture; não substituir por outra empresa",
            }
        # Do not propagate unnecessary personal documents to LLM, traces or exports.
        qsa = data.get("qsa")
        return {
            "status": "validated",
            "cnpj": cnpj,
            "source": source,
            "consulted_at": now(),
            "name": data.get("razao_social"),
            "establishment_type": data.get("identificador_matriz_filial"),
            "qsa_available": isinstance(qsa, list),
            "qsa": [
                {
                    "name": s.get("nome_socio", "Não informado"),
                    "role": s.get("qualificacao_socio"),
                    "identity_confirmed": False,
                }
                for s in qsa or []
            ],
            "limitation": "Ocorrência cadastral atual; não confirma identidade entre empresas nem sócios históricos.",
        }

    def sanctions(self, cnpj: str) -> dict:
        path = (
            self.settings.sample_dir / "sanctions.json"
            if self.settings.mode == "dummy"
            else self.settings.data_dir / "sanctions.json"
        )
        if not path.exists():
            return {"status": "unavailable", "cnpj": cnpj, "reason": "CEIS/CNEP não carregados"}
        doc = json.loads(path.read_text())
        if set(doc.get("loaded", [])) != {"ceis", "cnep"}:
            return {"status": "unavailable", "cnpj": cnpj, "reason": "Carga incompleta de CEIS/CNEP"}
        return {
            "status": "validated",
            "cnpj": cnpj,
            "source": doc["source"],
            "snapshot_hash": stable_id(doc),
            "reference_date": doc["reference_date"],
            "records": [r for r in doc["records"] if r["cnpj"] == cnpj],
            "limitation": "Ausência de registro não certifica regularidade; snapshot não é histórico completo.",
        }

    def documents(self, query: str) -> dict:
        if self.settings.mode == "dummy":
            docs = json.loads((self.settings.sample_dir / "documents.json").read_text())
            return {"status": "validated", "backend": "dummy", "documents": docs}
        from mapa_fornecedores.adapters.configuration import load_config

        load_config()
        if not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_KEY"):
            return {
                "status": "unavailable",
                "backend": "supabase_pgvector",
                "reason": "Supabase não configurado; não usar fallback sintético",
            }
        from langchain_openai import OpenAIEmbeddings
        from supabase import create_client

        try:
            vector = OpenAIEmbeddings(model="text-embedding-3-small").embed_query(query)
            client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])
            rows = (
                client.rpc(
                    "match_documents",
                    {"query_embedding": vector, "match_count": 3, "filter": {"approved": True}},
                )
                .execute()
                .data
            )
            return {
                "status": "validated" if rows else "unavailable",
                "backend": "supabase_pgvector",
                "documents": rows,
                "reason": None if rows else "Nenhum trecho aprovado encontrado",
            }
        except Exception as exc:
            return {
                "status": "unavailable",
                "backend": "supabase_pgvector",
                "reason": "Recuperação falhou",
                "error_type": type(exc).__name__,
            }

    def run(self, scope: Scope, cnpjs: list[str]) -> dict:
        records, ids = {}, []
        documents = self.documents("Regras CEAP e limites da investigação de fornecedores")
        for cnpj in cnpjs[: scope.enrich_limit]:
            company, sanctions = self.company(cnpj), self.sanctions(cnpj)
            public_sources = {
                base: PublicSources(self.settings.public_sources).lookup(base, cnpj, mode=self.settings.mode)
                for base in GROUPS
            }
            if self.settings.mode == "integrated" and public_sources["ibama"]["status"] == "unavailable":
                from mapa_fornecedores.adapters.ibama import lookup_ibama

                public_sources["ibama"] = lookup_ibama(cnpj)
            payload = {
                "company": company,
                "sanctions": sanctions,
                "documents": documents,
                "public_sources": public_sources,
            }
            evidence = make_evidence(
                self.store,
                kind="research",
                scope=scope,
                source=company.get("source", "Cadastro indisponível"),
                snapshot_hash=stable_id(payload),
                payload=payload,
                collected_at=now(),
                agent="researcher",
                task_id=f"research:{cnpj}",
                status="validated" if company["status"] == "validated" else "unavailable",
                limitations=["Cadastro atual não comprova quadro societário no período da despesa."],
            )
            records[cnpj] = payload
            ids.append(evidence.id)
        return {"research": records, "evidence_ids": ids}
