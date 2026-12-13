"""Public demo start-up: allowed web origins, first-run seeding and the Shruti warm-up."""
import logging
import os

import pytest

from backend import config, startup
from backend.asr import transcribe


def test_origins_default_to_any_for_local_development():
    assert config.allowed_origins({}) == ["*"]
    assert config.allowed_origins({"ALLOWED_ORIGINS": "  "}) == ["*"]


def test_origins_are_read_from_a_comma_separated_list():
    env = {"ALLOWED_ORIGINS": "https://a.static.hf.space/, http://localhost:8081"}
    assert config.allowed_origins(env) == ["https://a.static.hf.space", "http://localhost:8081"]


@pytest.mark.parametrize("demo, missing, expected", [(True, True, 1), (True, False, 0), (False, True, 0)])
def test_seeds_only_a_new_demo_database(monkeypatch, demo, missing, expected):
    calls = []
    monkeypatch.setattr(config, "DEMO_MODE", demo)
    monkeypatch.setattr("backend.seed_demo.seed", lambda session: calls.append(1))
    startup.seed_if_new(missing)
    assert len(calls) == expected


def test_database_missing(tmp_path):
    file = tmp_path / "demo.db"
    assert startup.database_missing(str(file))
    file.touch()
    assert not startup.database_missing(str(file))
    assert not startup.database_missing(":memory:")


def test_warm_up_does_nothing_when_asr_is_off(monkeypatch):
    monkeypatch.delenv("ASR_ENABLED", raising=False)
    monkeypatch.setattr(transcribe, "warm_up", lambda: pytest.fail("must not load the model"))
    startup.warm_up_asr()


def test_failed_warm_up_turns_asr_off_with_one_warning(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("ASR_ENABLED", "1")
    monkeypatch.setenv("ASR_MODEL_PATH", str(tmp_path / "no-such-model.cact"))
    with caplog.at_level(logging.WARNING):
        startup.warm_up_asr()
    assert os.environ["ASR_ENABLED"] == "0"
    assert len([r for r in caplog.records if r.levelno >= logging.WARNING]) == 1
