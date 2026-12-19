from mapa_fornecedores.contracts import Scope
from mapa_fornecedores.domain.payments import analyze
from mapa_fornecedores.evaluation.real_reference import references


def test_original_row_reference_catches_changed_aggregate_column(store, docs):
    scope = Scope(years=[2024, 2025], deputy_id=101, limit=1)
    expected = references(store, [scope])[0]
    assert expected["companies"] == {docs["a"]: 53030}
    assert expected["profiles"][docs["a"]]["annual"] == {"2024": 23030, "2025": 30000}
    assert expected["ceap_total_cents"] == 92030 and expected["deputy_total_cents"] == 66030
    with store.connect() as connection:
        connection.execute("UPDATE payments SET amount_cents=amount_cents+1 WHERE cnpj=?", (docs["a"],))
    assert references(store, [scope])[0] == expected
    actual = analyze(store, scope)["analysis"]
    assert actual["profiles"][0]["total_cents"] != expected["companies"][docs["a"]]


def test_reference_empty_scope_and_global_shared_supplier(store, docs):
    global_scope = Scope(years=[2024, 2025])
    empty = Scope(years=[2024, 2025], deputy_id=999999)
    global_result, no_result = references(store, [global_scope, empty])
    assert list(global_result["companies"]) == [docs["a"]]
    assert no_result["companies"] == {} and no_result["deputy_total_cents"] == 0
    assert no_result["ceap_total_cents"] == global_result["ceap_total_cents"]
