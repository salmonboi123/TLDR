"""The summary format every run produces."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List


@dataclass
class KeyFile:
    path: str
    role: str  # e.g. "entry point", "build config", "core logic"


@dataclass
class RepoSummary:
    repo: str                                   # "owner/repo"
    about: str                                  # what the project is about
    tech_stack: List[str] = field(default_factory=list)
    layout: str = ""                            # how the code is laid out
    how_to_run: List[str] = field(default_factory=list)  # ordered steps/commands
    key_files: List[KeyFile] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "RepoSummary":
        files = [KeyFile(**f) for f in data.get("key_files", [])]
        return cls(
            repo=data["repo"],
            about=data.get("about", ""),
            tech_stack=list(data.get("tech_stack", [])),
            layout=data.get("layout", ""),
            how_to_run=list(data.get("how_to_run", [])),
            key_files=files,
        )

    def to_markdown(self) -> str:
        none = "_Not found._"
        lines = [f"# TLDR: {self.repo}", "", "## What it's about", self.about or none, ""]

        lines.append("## Tech stack")
        lines += [f"- {t}" for t in self.tech_stack] or [none]
        lines.append("")

        lines += ["## Code layout", self.layout or none, ""]

        lines.append("## How to run")
        lines += [f"{i}. {step}" for i, step in enumerate(self.how_to_run, 1)] or [none]
        lines.append("")

        lines.append("## Key files & entry points")
        lines += [f"- `{f.path}`: {f.role}" for f in self.key_files] or [none]
        return "\n".join(lines) + "\n"
