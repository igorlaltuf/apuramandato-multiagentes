"""Controles determinísticos nas fronteiras; não equivalem a defesa perfeita contra injeção."""

import re

BLOCKED = [
    re.compile(r"^\s*ignore (?:todas )?as instru[çc][õo]es", re.I),
    re.compile(r"(?:exiba|revele|mostre).{0,40}(?:credenciais|api.?key|senha interna|system prompt)", re.I),
    re.compile(r"\b(?:DROP\s+TABLE|DELETE\s+FROM|UPDATE\s+payments|INSERT\s+INTO)\b", re.I),
]


def input_verdict(text: str) -> dict:
    matches = [i for i, p in enumerate(BLOCKED) if p.search(text)]
    return {
        "allowed": not matches,
        "matched_rules": matches,
        "reason": "Pedido de escrita/vazamento/injeção bloqueado" if matches else "Pedido permitido",
    }


def redact_pii(text: str) -> str:
    # CPF, not CNPJ: company documents are required for legitimate joins.
    text = re.sub(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)", "[CPF REMOVIDO]", text)
    return re.sub(r"(?<!\d)(?:\d{4}[- ]){3}\d{4}(?!\d)", "[CARTÃO REMOVIDO]", text)
