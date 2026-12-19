import pytest

from mapa_fornecedores.presentation.appearance import activity_after
from mapa_fornecedores.presentation.search_scope import search_scope


def test_question_controls_years_cnpj_deputy_and_category(store):
    scope = search_scope(store, "Deputado ID 101, CNPJ 11.222.333/0001-81, combustível em 2025")
    assert scope.years == [2025]
    assert scope.deputy_id == 101
    assert scope.cnpjs == ["11222333000181"]
    assert "COMBUST" in scope.category.upper()


@pytest.mark.parametrize("period", ["2023 a 2025", "2023 até 2025", "2023-2025", "entre 2023 e 2025"])
def test_explicit_period_preserves_all_requested_years(store, period):
    assert search_scope(store, f"Fornecedores em {period}").years == [2023, 2024, 2025]


def test_unspecified_period_uses_available_years_but_not_a_hidden_deputy(store):
    scope = search_scope(store, "Mapeie os maiores fornecedores")
    assert scope.years == [2024, 2025]
    assert scope.deputy_id is None
    assert scope.category is None
    assert search_scope(store, "Todas as categorias, incluindo combustível").category is None


def test_conflicting_filters_request_clarification_instead_of_silently_selecting(store):
    with pytest.raises(ValueError, match="apenas um deputado"):
        search_scope(store, "Compare ID 101 e ID 202 em 2025")
    with pytest.raises(ValueError, match="intervalo crescente"):
        search_scope(store, "Fornecedores de 2025 a 2023")


def test_animation_starts_with_actual_dispatch_and_does_not_keep_finished_agent_active():
    assert activity_after({"supervisor": {"next": "researcher"}}) == "researcher"
    assert activity_after({"researcher": {"research": {"cnpj": {}}}}) == "supervisor"
    assert activity_after({"supervisor": {"next": "auditor"}}) == "auditor"
    assert activity_after({"supervisor": {"next": "human"}}) is None
    assert activity_after({"__interrupt__": []}) is None
    assert activity_after({"router": {"status": "clarification_required"}}) is None
    assert activity_after({"researcher": {"error": "Fonte indisponível"}}) is None
