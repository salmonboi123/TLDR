"""Pick which files from the repo get sent to the model, within a size budget."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Optional

CHARS_PER_TOKEN = 4              # rough estimate, good enough for budgeting
DEFAULT_TOKEN_BUDGET = 40_000    # total for file contents
MAX_FILE_CHARS = 12_000          # longer files get truncated
MAX_FILE_BYTES = 500_000         # bigger files are skipped entirely
MAX_TREE_LINES = 400

SKIP_DIRS = {
    ".git", "node_modules", "vendor", "third_party", "dist", "build", "out", "target",
    "bin", "obj", ".venv", "venv", "env", "__pycache__", ".tox", ".mypy_cache",
    ".pytest_cache", ".idea", ".vscode", ".next", ".nuxt", "coverage", ".gradle",
    "Pods", "DerivedData", ".terraform", "site-packages",
}
SKIP_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock",
    "Cargo.lock", "go.sum", "composer.lock", "Gemfile.lock", "uv.lock", ".DS_Store",
}
SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".svg", ".webp", ".pdf", ".zip",
    ".gz", ".tar", ".7z", ".jar", ".class", ".so", ".dll", ".dylib", ".exe", ".o", ".a",
    ".bin", ".dat", ".db", ".sqlite", ".mp3", ".mp4", ".wav", ".mov", ".woff", ".woff2",
    ".ttf", ".otf", ".eot", ".pyc", ".min.js", ".map", ".lock", ".bit", ".pkl", ".pt",
    ".onnx", ".h5", ".npy", ".parquet", ".ipynb",
}

MANIFESTS = {
    "package.json", "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt",
    "Pipfile", "environment.yml", "Cargo.toml", "go.mod", "pom.xml", "build.gradle",
    "build.gradle.kts", "CMakeLists.txt", "Makefile", "meson.build", "Gemfile",
    "composer.json", "mix.exs", "pubspec.yaml", "Package.swift", "deno.json",
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yaml",
    "tsconfig.json", "vite.config.ts", "vite.config.js", "next.config.js", "Justfile",
}
LOW_VALUE_DIRS = {
    "test", "tests", "spec", "specs", "__tests__", "testing", "testdata", "fixtures",
    "e2e", "bench", "benchmarks", "examples", "example", "samples", "sample",
    "scripts", "ci", ".github", "docs", "doc",
}
KEY_DOC_STEMS = {
    "contributing", "usage", "install", "installation", "getting-started",
    "getting_started", "quickstart", "architecture", "overview", "design",
}
ENTRY_STEMS ={"main", "index", "app", "server", "cli", "__main__", "manage", "run", "lib", "mod", "top"}
SOURCE_EXTS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".kt", ".c", ".h", ".cc",
    ".cpp", ".hpp", ".cs", ".rb", ".php", ".swift", ".scala", ".sv", ".v", ".vhd", ".vhdl",
    ".m", ".lua", ".dart", ".ex", ".exs", ".hs", ".jl", ".r", ".sh", ".zig",
}


@dataclass
class SelectedFile:
    path: str          # relative to repo root, with "/"
    content: str
    truncated: bool = False


@dataclass
class RepoContext:
    tree: str
    files: list[SelectedFile] = field(default_factory=list)
    skipped_for_budget: int = 0
    total_files: int = 0

    @property
    def approx_tokens(self) -> int:
        chars = len(self.tree) + sum(len(f.content) for f in self.files)
        return chars // CHARS_PER_TOKEN


def _skip_path(rel: PurePosixPath) -> bool:
    if any(part in SKIP_DIRS or (part.startswith(".") and part not in {".github"})
           for part in rel.parts[:-1]):
        return True
    name = rel.name.lower()
    if rel.name in SKIP_FILES:
        return True
    return any(name.endswith(ext) for ext in SKIP_EXTS)


def list_files(root: Path) -> list[PurePosixPath]:
    files = []
    for p in root.rglob("*"):
        if p.is_symlink() or not p.is_file():
            continue
        rel = PurePosixPath(p.relative_to(root).as_posix())
        if not _skip_path(rel):
            files.append(rel)
    return sorted(files)


def build_tree(files: list[PurePosixPath], max_lines: int = MAX_TREE_LINES) -> str:
    """Indented directory tree, collapsed when it gets too long."""
    lines, seen_dirs = [], set()
    for f in files:
        for depth, parent in enumerate(reversed(f.parents[:-1]) if f.parents else []):
            if parent not in seen_dirs:
                seen_dirs.add(parent)
                lines.append("  " * depth + parent.name + "/")
        lines.append("  " * (len(f.parts) - 1) + f.name)
    if len(lines) > max_lines:
        hidden = len(lines) - max_lines
        lines = lines[:max_lines] + [f"... ({hidden} more entries not shown)"]
    return "\n".join(lines)


def priority(rel: PurePosixPath, focus: Optional[str] = None) -> tuple:
    """Lower sorts first. Returns (tier, depth, path)."""
    name, stem, ext = rel.name, rel.stem.lower(), rel.suffix.lower()
    depth = len(rel.parts) - 1
    in_focus = focus is None or str(rel) == focus or str(rel).startswith(focus.rstrip("/") + "/")

    if stem == "readme" and depth == 0:
        tier = 0
    elif name in MANIFESTS and (depth == 0 or (
        depth == 1 and rel.parts[0].lower() not in LOW_VALUE_DIRS | {"docs", "doc"}
    )):
        tier = 1
    elif stem == "readme" and in_focus and focus:
        tier = 1
    elif stem in ENTRY_STEMS and ext in SOURCE_EXTS and depth <= 2:
        tier = 2
    elif stem in KEY_DOC_STEMS and ext in {".md", ".rst", ".txt", ""}:
        tier = 3
    elif ext in SOURCE_EXTS:
        tier = 4
    elif name in MANIFESTS:
        tier = 5
    elif ext in {".md", ".rst", ".txt", ".toml", ".yaml", ".yml", ".json", ".cfg", ".ini"}:
        tier = 6
    else:
        tier = 7

    # Tests, examples and benchmarks explain less about the project than its source.
    if tier >= 2 and tier != 3 and not (focus and in_focus) and any(p.lower() in LOW_VALUE_DIRS for p in rel.parts[:-1]):
        tier += 4

    if focus and in_focus and tier >= 2:
        tier -= 1.5  # pull the requested folder ahead of the rest of the repo
    return (tier, depth, str(rel))


def _read_text(path: Path) -> Optional[str]:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:8192]:
        return None  # binary
    return data.decode("utf-8", errors="replace")


def select_files(
    root: Path, focus: Optional[str] = None, token_budget: int = DEFAULT_TOKEN_BUDGET
) -> RepoContext:
    files = list_files(root)
    ctx = RepoContext(tree=build_tree(files), total_files=len(files))
    budget_chars = token_budget * CHARS_PER_TOKEN

    for rel in sorted(files, key=lambda r: priority(r, focus)):
        text = _read_text(root / rel)
        if text is None or not text.strip():
            continue
        truncated = len(text) > MAX_FILE_CHARS
        if truncated:
            text = text[:MAX_FILE_CHARS]
        if len(text) > budget_chars:
            if budget_chars >= 2_000:  # use the leftover on a partial file
                text, truncated = text[:budget_chars], True
            else:
                ctx.skipped_for_budget += 1
                continue
        ctx.files.append(SelectedFile(str(rel), text, truncated))
        budget_chars -= len(text)
    return ctx
