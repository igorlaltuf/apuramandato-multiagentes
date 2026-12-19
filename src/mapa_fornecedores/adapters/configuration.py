"""Carrega somente configurações autorizadas; não copia nem imprime segredos."""

import os
from pathlib import Path

from dotenv import dotenv_values

ALLOWED = {
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_ORG_ID",
    "LANGSMITH_API_KEY",
    "LANGSMITH_PROJECT",
    "LANGSMITH_ENDPOINT",
    "LANGSMITH_TRACING",
    "SUPABASE_URL",
    "SUPABASE_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
}
ALIASES = {
    "LANGCHAIN_API_KEY": "LANGSMITH_API_KEY",
    "LANGCHAIN_PROJECT": "LANGSMITH_PROJECT",
    "LANGCHAIN_TRACING_V2": "LANGSMITH_TRACING",
    "LANGCHAIN_ENDPOINT": "LANGSMITH_ENDPOINT",
    "SUPABASE_SERVICE_ROLE_KEY": "SUPABASE_KEY",
}


def load_config():
    local = dotenv_values(".env")
    path = os.getenv("MAPA_CONFIG_FILE") or local.get("MAPA_CONFIG_FILE")
    values = dotenv_values(path) if path and Path(path).is_file() else {}
    selected = {}
    for layer in [values, local]:
        for key, value in layer.items():
            target = ALIASES.get(key, key)
            if target in ALLOWED and value:
                selected[target] = value
    for key, value in selected.items():
        os.environ.setdefault(key, value)
    return {key: bool(os.getenv(key)) for key in ALLOWED}
