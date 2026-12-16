import os
import stat

import pytest

from tldr import keystore
from tldr.keystore import ApiKeyError

GOOD = "sk-ant-api03-abcdefghijklmnop1234"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("TLDR_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def answers(*values):
    it = iter(values)
    return lambda _prompt="": next(it)


def test_env_var_wins(monkeypatch):
    keystore.save_key("sk-ant-saved-key-0000000000")
    monkeypatch.setenv("ANTHROPIC_API_KEY", GOOD)
    assert keystore.get_api_key(interactive=False) == GOOD


def test_saved_key_used_without_prompt():
    keystore.save_key(GOOD)
    assert keystore.get_api_key(interactive=False) == GOOD


def test_no_key_non_interactive_errors():
    with pytest.raises(ApiKeyError, match="--set-key"):
        keystore.get_api_key(interactive=False)


def test_prompt_and_save():
    key = keystore.prompt_for_key(ask_secret=answers(GOOD), ask=answers("y"))
    assert key == GOOD and keystore.saved_key() == GOOD
    if os.name != "nt":
        mode = stat.S_IMODE(keystore.config_path().stat().st_mode)
        assert mode == 0o600


def test_prompt_without_saving():
    key = keystore.prompt_for_key(ask_secret=answers(GOOD), ask=answers("n"))
    assert key == GOOD and keystore.saved_key() is None


def test_prompt_retries_bad_input():
    key = keystore.prompt_for_key(ask_secret=answers("", "not-a-key", GOOD), ask=answers("n"))
    assert key == GOOD


def test_prompt_gives_up_after_attempts():
    with pytest.raises(ApiKeyError):
        keystore.prompt_for_key(ask_secret=answers("x", "y", "z"), ask=answers("n"))


def test_prompt_cancel():
    def cancel(_):
        raise KeyboardInterrupt
    with pytest.raises(ApiKeyError, match="Cancelled"):
        keystore.prompt_for_key(ask_secret=cancel)


def test_forget_key():
    keystore.save_key(GOOD)
    assert keystore.forget_key() is True
    assert keystore.saved_key() is None
    assert keystore.forget_key() is False


def test_mask_hides_middle():
    m = keystore.mask(GOOD)
    assert m.startswith("sk-ant-api") and m.endswith("1234") and "abcdefgh" not in m