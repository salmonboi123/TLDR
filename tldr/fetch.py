"""Download a public GitHub repo with a shallow git clone."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Tuple

from .url_parser import RepoRef

CLONE_TIMEOUT_S = 180


class FetchError(RuntimeError):
    """The repo couldn't be downloaded (missing, private, network, timeout...)."""


@dataclass
class FetchedRepo:
    ref: RepoRef
    path: Path              # local checkout root
    branch: Optional[str]   # resolved branch/tag (None = default branch)
    subpath: Optional[str]  # folder/file inside the repo to focus on
    commit: str             # HEAD commit SHA

    def cleanup(self) -> None:
        shutil.rmtree(self.path.parent, ignore_errors=True)

    def __enter__(self) -> "FetchedRepo":
        return self

    def __exit__(self, *exc) -> None:
        self.cleanup()


def _git(args: list[str], cwd: Optional[Path] = None, timeout: int = 60) -> str:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")  # never prompt for a password
    try:
        out = subprocess.run(
            ["git", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout
        )
    except FileNotFoundError:
        raise FetchError("git is not installed or not on PATH.")
    except subprocess.TimeoutExpired:
        raise FetchError(f"git {args[0]} timed out after {timeout}s.")
    if out.returncode != 0:
        msg = (out.stderr or out.stdout).strip()
        low = msg.lower()
        if "not found" in low or "could not read username" in low or "authentication" in low:
            raise FetchError("Repository not found. Check the link, and note only public repos are supported.")
        raise FetchError(f"git {args[0]} failed: {msg}")
    return out.stdout


def list_remote_refs(clone_url: str) -> list[str]:
    """Branch and tag names on the remote."""
    out = _git(["ls-remote", "--heads", "--tags", clone_url])
    names = []
    for line in out.splitlines():
        ref = line.split("\t", 1)[-1]
        for prefix in ("refs/heads/", "refs/tags/"):
            if ref.startswith(prefix):
                names.append(ref[len(prefix):].removesuffix("^{}"))
    return names


def resolve_branch(
    branch: Optional[str], subpath: Optional[str], remote_refs: Iterable[str]
) -> Tuple[Optional[str], Optional[str]]:
    """Fix up branch names that contain "/".

    The URL parser treats /tree/feature/login/src as branch="feature",
    subpath="login/src". If the remote has a branch "feature/login",
    return ("feature/login", "src") instead. The longest match wins.
    """
    if not branch:
        return None, subpath
    refs = set(remote_refs)
    segments = [branch] + (subpath.split("/") if subpath else [])
    for n in range(len(segments), 0, -1):
        candidate = "/".join(segments[:n])
        if candidate in refs:
            rest = "/".join(segments[n:]) or None
            return candidate, rest
    raise FetchError(f"Branch or tag '{branch}' doesn't exist in this repository.")


def fetch_repo(ref: RepoRef) -> FetchedRepo:
    """Shallow-clone the repo into a temp folder. Call .cleanup() when done
    (or use it as a context manager)."""
    branch, subpath = ref.branch, ref.subpath
    if branch:
        branch, subpath = resolve_branch(branch, subpath, list_remote_refs(ref.clone_url))

    tmp = Path(tempfile.mkdtemp(prefix="tldr-"))
    dest = tmp / ref.repo
    args = ["clone", "--depth", "1", "--single-branch", "--no-tags", "--quiet"]
    if branch:
        args += ["--branch", branch]
    args += [ref.clone_url, str(dest)]
    try:
        _git(args, timeout=CLONE_TIMEOUT_S)
        commit = _git(["rev-parse", "HEAD"], cwd=dest).strip()
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise

    if subpath and not (dest / subpath).exists():
        shutil.rmtree(tmp, ignore_errors=True)
        raise FetchError(f"Path '{subpath}' doesn't exist on branch '{branch}'.")

    return FetchedRepo(ref=ref, path=dest, branch=branch, subpath=subpath, commit=commit)
