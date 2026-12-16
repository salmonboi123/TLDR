import pytest

from tldr.fetch import FetchError, resolve_branch

REFS = ["main", "dev", "feature/login", "feature/login-v2", "v1.0"]


def test_default_branch():
    assert resolve_branch(None, None, REFS) == (None, None)


def test_simple_branch():
    assert resolve_branch("dev", "src/core", REFS) == ("dev", "src/core")


def test_branch_with_slash():
    assert resolve_branch("feature", "login/src", REFS) == ("feature/login", "src")
    assert resolve_branch("feature", "login", REFS) == ("feature/login", None)


def test_tag():
    assert resolve_branch("v1.0", None, REFS) == ("v1.0", None)


def test_missing_branch():
    with pytest.raises(FetchError):
        resolve_branch("nope", None, REFS)
