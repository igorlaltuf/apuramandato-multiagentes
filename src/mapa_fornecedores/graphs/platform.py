"""Entrada para Agent Server. A persistência do grafo é fornecida pelo runtime."""

from mapa_fornecedores.adapters.configuration import load_config
from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.graphs.workflow import build_workflow
from mapa_fornecedores.runtime import setup_sample
from mapa_fornecedores.settings import Settings

load_config()
settings = Settings()
if settings.mode == "dummy":
    setup_sample(settings)
graph = build_workflow(settings, Store(settings.database))
