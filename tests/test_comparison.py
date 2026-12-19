from comparisons.agents_sdk.component import langgraph_component, sdk_component
from mapa_fornecedores.contracts import Scope


def test_two_frameworks_execute_same_research(settings, store, docs):
    scope = Scope(years=[2024], cnpjs=[docs["a"]])
    lg = langgraph_component(settings, store, scope, [docs["a"]])
    sdk = sdk_component(settings, store, scope, [docs["a"]])
    assert lg["research"][docs["a"]]["company"]["cnpj"] == docs["a"]
    assert sdk["research"][docs["a"]]["company"]["cnpj"] == docs["a"]
    assert lg["research"][docs["a"]]["sanctions"] == sdk["research"][docs["a"]]["sanctions"]
