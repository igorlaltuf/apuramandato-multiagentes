import pytest
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from mapa_fornecedores.adapters.structured import reliable_structured


class Result(BaseModel):
    count: int


class Provider:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.prompts = []

    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        self.prompts.append(prompt)
        result = next(self.responses)
        if isinstance(result, Exception):
            raise result
        return result


def test_schema_retry_uses_feedback_and_has_two_attempt_budget():
    provider = Provider([{"count": "invalid secret-value"}, {"count": 2}])
    out = reliable_structured(provider, Result).invoke("Pedido original")
    assert out.count == 2
    assert len(provider.prompts) == 2
    assert provider.prompts[1].startswith("Pedido original")
    assert "violou o contrato" in provider.prompts[1]
    assert "secret-value" not in provider.prompts[1]


def test_parser_retry_preserves_system_and_original_data():
    provider = Provider([OutputParserException("Invalid output"), {"count": 1}])
    prompt = [SystemMessage(content="Regra original"), HumanMessage(content="Fatos originais")]
    reliable_structured(provider, Result).invoke(prompt)
    assert provider.prompts[1][:2] == prompt
    assert len(prompt) == 2


def test_second_invalid_output_fails_without_third_call():
    provider = Provider([{"count": "invalid"}, {"count": "invalid"}, {"count": 1}])
    with pytest.raises(ValueError):
        reliable_structured(provider, Result).invoke("Original")
    assert len(provider.prompts) == 2


def test_service_error_is_not_a_schema_retry():
    provider = Provider([TimeoutError("Service timed out"), {"count": 1}])
    with pytest.raises(TimeoutError):
        reliable_structured(provider, Result).invoke("Original")
    assert len(provider.prompts) == 1
