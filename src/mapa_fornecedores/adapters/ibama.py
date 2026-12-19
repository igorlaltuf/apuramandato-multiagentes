"""Consulta oficial Pamgia por CNPJ, com validação de identidade e completude."""

from datetime import UTC, datetime

import httpx

from mapa_fornecedores.adapters.public_sources import DATASETS, LABELS, money
from mapa_fornecedores.contracts import now, stable_id
from mapa_fornecedores.domain.guardrails import redact_pii
from mapa_fornecedores.domain.identity import normalize_cnpj

LAYER = (
    "https://pamgia.ibama.gov.br/server/rest/services/app_dadosabertos/adm_auto_infracao_p/FeatureServer/0"
)
FIELDS = [
    "objectid",
    "seq_auto_infracao",
    "num_auto_infracao",
    "ser_auto_infracao",
    "cpf_cnpj_infrator",
    "des_status_formulario",
    "ds_sit_auto_aie",
    "sit_cancelado",
    "val_auto_infracao",
    "dat_hora_auto_infracao",
    "des_auto_infracao",
    "municipio",
    "uf",
    "num_processo",
    "ultima_atualizacao_relatorio",
]
LIMITATION = (
    DATASETS["ibama"]["limitation"] + " Fonte: camada de autos da Pamgia; pode haver autos sem "
    "georreferenciamento ausentes desta camada. A fonte informa repetição de autos por pontos ou atributos; "
    "atributos idênticos são deduplicados, e a contagem não é certificado de total de infrações."
)


def timestamp(value):
    if value is None:
        return None
    return datetime.fromtimestamp(value / 1000, tz=UTC).isoformat()


def lookup_ibama(cnpj: str, *, client=None, limit=20):
    cnpj = normalize_cnpj(cnpj)
    formatted = f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"
    where = f"cpf_cnpj_infrator IN ('{cnpj}','{formatted}')"
    result = {
        "base": "ibama",
        "source": LABELS["ibama"],
        "cnpj": cnpj,
        "consulted_at": now(),
        "status": "unavailable",
        "records": [],
        "record_count": 0,
        "snapshots": [],
        "missing_datasets": ["ibama"],
        "reason": None,
        "limitation": LIMITATION,
    }
    owned = client is None
    client = client or httpx.Client(timeout=30, follow_redirects=True)

    def query(params):
        response = client.get(LAYER + "/query", params={"f": "json", "returnGeometry": "false", **params})
        response.raise_for_status()
        data = response.json()
        if "error" in data or data.get("exceededTransferLimit"):
            raise ValueError("Resposta Ibama incompleta ou com erro")
        return data

    try:
        data = query({"where": where, "returnIdsOnly": "true"})
        if "objectIds" not in data:
            raise ValueError("Resposta Ibama sem identificação dos registros")
        ids = data["objectIds"] or []
        if len(ids) != len(set(ids)) or len(ids) > 10000:
            raise ValueError("Conjunto de IDs Ibama inválido ou excede orçamento por CNPJ")
        records, seen_ids = {}, set()
        references = set()
        for start in range(0, len(ids), 500):
            batch = ids[start : start + 500]
            features = query({"objectIds": ",".join(map(str, batch)), "outFields": ",".join(FIELDS)})
            if "features" not in features:
                raise ValueError("Resposta Ibama sem atributos")
            returned = []
            for feature in features["features"]:
                item = feature["attributes"]
                if normalize_cnpj(item["cpf_cnpj_infrator"]) != cnpj:
                    raise ValueError("Ibama devolveu registro de outro CNPJ")
                returned.append(item["objectid"])
                record = {
                    "dataset": "ibama",
                    "cnpj": cnpj,
                    "record_id": item["num_auto_infracao"],
                    "auto_sequence": item.get("seq_auto_infracao"),
                    "series": item.get("ser_auto_infracao"),
                    "status": item.get("des_status_formulario"),
                    "administrative_status": item.get("ds_sit_auto_aie"),
                    "cancelled": item.get("sit_cancelado"),
                    "amount_cents": money(item.get("val_auto_infracao")),
                    "date": timestamp(item.get("dat_hora_auto_infracao")),
                    "description": redact_pii(item.get("des_auto_infracao") or ""),
                    "municipality": item.get("municipio"),
                    "uf": item.get("uf"),
                    "process": item.get("num_processo"),
                }
                if not record["record_id"]:
                    raise ValueError("Auto Ibama sem identificador")
                records[stable_id(record)] = record
                reference = timestamp(item.get("ultima_atualizacao_relatorio"))
                if reference:
                    references.add(reference[:10])
            if len(returned) != len(set(returned)) or set(returned) != set(batch):
                raise ValueError("Ibama omitiu ou duplicou IDs na recuperação de atributos")
            seen_ids.update(returned)
        if seen_ids != set(ids):
            raise ValueError("Consulta Ibama não percorreu todos os IDs")
        # Recheck IDs: a dataset change during the query must not become a complete negative.
        final_ids = query({"where": where, "returnIdsOnly": "true"})
        if "objectIds" not in final_ids or set(final_ids["objectIds"] or []) != set(ids):
            raise ValueError("Base Ibama mudou durante a consulta")
        values = list(records.values())
        snapshot = {
            "dataset": "ibama",
            "source": LABELS["ibama"],
            "source_url": LAYER,
            "reference_date": min(references) if references else None,
            "reference_label": "Atualização do relatório informada nos registros; sem data para resposta vazia",
            "collected_at": result["consulted_at"],
            "sha256": stable_id(values),
            "mode": "integrated",
            "coverage": {
                "cnpjs": [cnpj],
                "all_partitions_read": True,
                "where": where,
                "layer": "autos_de_infracao_p",
                "source_features": len(ids),
                "identical_duplicates_removed": len(ids) - len(values),
            },
        }
        result.update(
            status="validated",
            records=values[:limit],
            record_count=len(values),
            snapshots=[snapshot],
            missing_datasets=[],
            truncated=len(values) > limit,
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError, OverflowError) as exc:
        result["reason"] = f"Consulta oficial Pamgia indisponível ou incompatível: {type(exc).__name__}"
    finally:
        if owned:
            client.close()
    return result
