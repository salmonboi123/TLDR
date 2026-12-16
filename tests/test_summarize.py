import json
from types import SimpleNamespace

import pytest

from tldr.select import RepoContext, SelectedFile
from tldr.summarize import SummarizeError, build_prompt, parse_response, summarize

GOOD = {
    "about": "A demo.",
    "tech_stack": ["Python"],
    "layout": "src/ holds code.",
    "how_to_run": ["pip install .", "demo"],
    "key_files": [{"path": "src/main.py", "role": "entry point"}],
}


class FakeClient:
    def __init__(self, text):
        self.text, self.calls = text, []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.text)])


def ctx():
    return RepoContext(tree="README.md\nsrc/\n  main.py",
                       files=[SelectedFile("README.md", "# Demo")], total_files=2)


def test_parse_plain_and_fenced_json():
    for text in (json.dumps(GOOD), "```json\n" + json.dumps(GOOD) + "\n```",
                 "Here you go:\n" + json.dumps(GOOD)):
        s = parse_response(text, "o/r")
        assert s.about == "A demo." and s.key_files[0].path == "src/main.py"


def test_parse_tolerates_loose_types():
    s = parse_response(json.dumps({"about": "x", "tech_stack": "Go", "key_files": ["main.go"]}), "o/r")
    assert s.tech_stack == ["Go"] and s.key_files[0].path == "main.go" and s.how_to_run == []


def test_parse_rejects_non_json():
    with pytest.raises(SummarizeError):
        parse_response("Sorry, I can't.", "o/r")


def test_prompt_wraps_content_as_data():
    p = build_prompt("o/r", ctx(), focus="src")
    assert '<repository name="o/r">' in p and '<file path="README.md">' in p and "src" in p


def test_summarize_with_fake_client():
    client = FakeClient(json.dumps(GOOD))
    s = summarize("o/r", ctx(), model="test-model", client=client)
    assert s.repo == "o/r" and s.how_to_run == ["pip install .", "demo"]
    assert client.calls[0]["model"] == "test-model"
