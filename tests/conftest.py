import pytest

from cross_debate import state


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    monkeypatch.setenv("CROSS_DEBATE_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("CROSS_DEBATE_ACTIVE", raising=False)
    monkeypatch.delenv("CROSS_DEBATE_CALLER", raising=False)
    state._session.clear()
    state._debates.clear()
    yield
