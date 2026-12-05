"""Keep local authoring registries out of the developer profile during tests."""

import pytest


@pytest.fixture(autouse=True)
def private_registry(monkeypatch, tmp_path):
    monkeypatch.setenv("P2B_HOME", str(tmp_path / "p2b-state"))
