import pytest

from mapa_fornecedores.graphs.workflow import EditorialText


def test_editorial_schema_uses_explicit_objects_instead_of_dynamic_keys():
    schema = EditorialText.model_json_schema()
    assert schema["properties"]["profiles"]["type"] == "array"
    item = schema["$defs"]["SupplierQuestions"]
    assert set(item["required"]) == {"cnpj", "questions"}
    assert "additionalProperties" not in item["properties"]["questions"]
    out = EditorialText(profiles=[{"cnpj": "123", "questions": ["Qual contrato?"]}])
    assert out.question_map({"123"}) == {"123": ["Qual contrato?"]}


@pytest.mark.parametrize(
    "profiles",
    [
        [{"cnpj": "456", "questions": []}],
        [{"cnpj": "123", "questions": []}, {"cnpj": "123", "questions": []}],
    ],
)
def test_editorial_rejects_unknown_and_duplicate_suppliers(profiles):
    with pytest.raises(ValueError):
        EditorialText(profiles=profiles).question_map({"123"})
