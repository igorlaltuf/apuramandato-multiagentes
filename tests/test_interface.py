from pathlib import Path

from streamlit.testing.v1 import AppTest

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.presentation.search_history import previous_searches
from mapa_fornecedores.runtime import state


def test_interface_investigation_reaches_human_review(settings, monkeypatch):
    monkeypatch.setenv("MAPA_DATA_DIR", str(settings.data_dir))
    monkeypatch.setenv("MAPA_MODE", "dummy")
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=30).run()
    assert not app.exception
    assert len(app.chat_input) == 1
    assert not app.sidebar.children
    assert not app.text_input
    app.chat_input[0].set_value("Mapeie os 5 maiores fornecedores em 2024 e 2025.").run()
    assert not app.exception
    assert any(s.value == "Revisão editorial humana" for s in app.subheader)
    assert any(s.value == "Dossiê — Em revisão" for s in app.subheader)
    assert any(s.value == "Histórico da busca" for s in app.subheader)
    assert any(s.value == "Achados dos agentes" for s in app.subheader)
    assert app.subheader[-1].value == "Resumo"
    assert not any("O que foi encontrado sobre" in s.value for s in app.subheader)
    assert len(app.chat_message) == 7
    assert any("**Pesquisador**" in m.value for m in app.markdown)
    assert any("**Revisão humana** · Aguardando você" in m.value for m in app.markdown)
    # A próxima busca não fica presa no checkpoint humano do pedido anterior.
    first_thread = app.session_state.thread
    first_request = previous_searches(Store(settings.database))[0]["request_id"]
    app.chat_input[0].set_value("Mapeie os 2 maiores fornecedores em 2025.").run()
    assert not app.exception
    assert app.session_state.thread != first_thread
    latest = state(settings, app.session_state.thread)["values"]
    assert latest["scope"]["years"] == [2025]
    assert latest["scope"]["limit"] == 2
    assert state(settings, first_thread)["next"] == ["human"]
    # Reabrir não roda agentes novamente e continua na versão escolhida após atualizar.
    import mapa_fornecedores.presentation.app as presentation

    def unexpected_execution(*args, **kwargs):
        raise AssertionError("Reabrir o histórico não deve executar agentes")

    monkeypatch.setattr(presentation, "run_next", unexpected_execution)
    app.button(key="previous-searches").click().run()
    assert not app.exception
    app.button(key=f"open-saved-{first_request}").click().run()
    assert not app.exception and not app.error
    assert app.session_state.thread == first_thread
    assert app.query_params["request"] == first_request
    app.run()
    assert not app.exception and app.session_state.thread == first_thread
