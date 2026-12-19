"""Validação numérica adaptada do ApuraMandato/src/identity.py (ver docs/baseline.md)."""

import re


def normalize_cnpj(value: str) -> str:
    value = re.sub(r"[./\-\s]", "", value)
    if not re.fullmatch(r"\d{14}", value) or len(set(value)) == 1:
        raise ValueError("Informe CNPJ numérico completo válido; nome/CPF mascarado não identifica empresa")
    digits = [int(v) for v in value]
    for length, weights in [
        (12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]),
        (13, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]),
    ]:
        rest = sum(a * b for a, b in zip(digits[:length], weights, strict=True)) % 11
        if digits[length] != (0 if rest < 2 else 11 - rest):
            raise ValueError("Dígitos verificadores do CNPJ inválidos")
    return value


def valid_cnpj(value: str) -> bool:
    try:
        normalize_cnpj(value)
        return True
    except ValueError:
        return False
