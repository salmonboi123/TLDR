from pathlib import Path

from tldr.select import select_files


def make_repo(root: Path) -> None:
    files = {
        "README.md": "# Demo\nA demo project.",
        "pyproject.toml": "[project]\nname='demo'",
        "src/demo/main.py": "print('hi')",
        "src/demo/util.py": "def f(): pass",
        "docs/guide.md": "Guide",
        "node_modules/pkg/index.js": "junk",
        "package-lock.json": "{}",
        ".git/config": "x",
    }
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    (root / "logo.png").write_bytes(b"\x89PNG\x00\x00")
    (root / "data.raw").write_bytes(b"abc\x00def")


def test_skips_noise_and_orders_by_priority(tmp_path):
    make_repo(tmp_path)
    ctx = select_files(tmp_path)
    paths = [f.path for f in ctx.files]
    assert paths[0] == "README.md"
    assert paths[1] == "pyproject.toml"
    assert paths.index("src/demo/main.py") < paths.index("src/demo/util.py")
    for junk in ["node_modules/pkg/index.js", "package-lock.json", ".git/config",
                 "logo.png", "data.raw"]:
        assert junk not in paths
        assert junk.split("/")[-1] not in ctx.tree or junk == "data.raw"
    assert "src/" in ctx.tree and "main.py" in ctx.tree


def test_budget_limits_content(tmp_path):
    (tmp_path / "README.md").write_text("r" * 5000)
    for i in range(20):
        (tmp_path / f"m{i}.py").write_text("x" * 5000)
    ctx = select_files(tmp_path, token_budget=3000)  # ~12k chars
    total = sum(len(f.content) for f in ctx.files)
    assert total <= 12_000
    assert ctx.files[0].path == "README.md"
    assert ctx.skipped_for_budget > 0


def test_focus_pulls_subfolder_forward(tmp_path):
    make_repo(tmp_path)
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "zzz.py").write_text("pass")
    ctx = select_files(tmp_path, focus="src/demo")
    paths = [f.path for f in ctx.files]
    assert paths.index("src/demo/util.py") < paths.index("other/zzz.py")
