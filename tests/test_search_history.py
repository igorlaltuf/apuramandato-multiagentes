from mapa_fornecedores.contracts import HumanDecision, Scope
from mapa_fornecedores.presentation.search_history import previous_searches, remember_search, saved_search
from mapa_fornecedores.runtime import resume, run_next, submit


def test_catalog_only_lists_explicitly_added_requests_without_backfill_or_deletion(settings, store):
    old = submit(settings, "older", "Pesquisa antiga", Scope(years=[2024]))
    current = submit(settings, "current", "Exemplo atual", Scope(years=[2025]))
    assert previous_searches(store) == []
    remember_search(store, current["request_id"])
    remember_search(store, current["request_id"])
    assert [r["question"] for r in previous_searches(store)] == ["Exemplo atual"]
    assert saved_search(settings, old["request_id"]) is None
    future = submit(settings, "future", "Próxima pesquisa", Scope(years=[2025]))
    remember_search(store, future["request_id"])
    assert [r["question"] for r in previous_searches(store)] == ["Próxima pesquisa", "Exemplo atual"]
    with store.connect(readonly=True) as connection:
        assert connection.execute("SELECT count(*) FROM requests").fetchone()[0] == 3


def test_history_loads_exact_request_after_thread_advances_and_only_current_review_is_editable(
    settings, store
):
    first = submit(settings, "reused", "Mapeie fornecedores em 2024", Scope(years=[2024], deputy_id=101))
    remember_search(store, first["request_id"])
    old = run_next(settings, "reused")["result"]
    from mapa_fornecedores.contracts import Dossier

    resume(
        settings,
        "reused",
        HumanDecision(
            action="approve",
            reviewer="Teste sintético",
            dossier_hash=Dossier.model_validate(old["dossier"]).content_hash(),
            comment="Aprovação de teste",
        ),
    )
    second = submit(settings, "reused", "Mapeie fornecedores em 2025", Scope(years=[2025], deputy_id=101))
    remember_search(store, second["request_id"])
    run_next(settings, "reused")
    historic = saved_search(settings, first["request_id"])
    assert historic["snapshot"]["values"]["scope"]["years"] == [2024]
    assert historic["snapshot"]["next"] == []
    assert historic["status"] == "approved"
    current = saved_search(settings, second["request_id"])
    assert current["snapshot"]["values"]["scope"]["years"] == [2025]
    assert current["snapshot"]["next"] == ["human"]
