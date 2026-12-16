from tldr.output import KeyFile, RepoSummary


def test_markdown_has_all_sections():
    s = RepoSummary(
        repo="owner/repo",
        about="A CLI that summarizes GitHub repos.",
        tech_stack=["Python 3.10+", "pytest"],
        layout="`tldr/` holds the package; `tests/` holds unit tests.",
        how_to_run=["pip install -e .", "tldr https://github.com/owner/repo"],
        key_files=[KeyFile("tldr/cli.py", "entry point")],
    )
    md = s.to_markdown()
    for heading in ["What it's about", "Tech stack", "Code layout", "How to run",
                    "Key files & entry points"]:
        assert f"## {heading}" in md
    assert "1. pip install -e ." in md
    assert "- `tldr/cli.py`: entry point" in md


def test_empty_sections_say_not_found():
    md = RepoSummary(repo="o/r", about="").to_markdown()
    assert md.count("_Not found._") == 5


def test_dict_round_trip():
    s = RepoSummary("o/r", "x", ["Go"], "flat", ["go run ."], [KeyFile("main.go", "entry")])
    assert RepoSummary.from_dict(s.to_dict()) == s
