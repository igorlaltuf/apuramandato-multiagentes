import json
from pathlib import Path

import pytest

from mapa_fornecedores.adapters.store import Store
from mapa_fornecedores.runtime import setup_sample
from mapa_fornecedores.settings import Settings


@pytest.fixture
def settings(tmp_path):
    s = Settings(data_dir=tmp_path / "runtime", sample_dir=Path("data/sample"), mode="dummy")
    setup_sample(s)
    return s


@pytest.fixture
def store(settings):
    return Store(settings.database)


@pytest.fixture
def docs():
    return json.loads(Path("data/sample/manifest.json").read_text())["documents"]
