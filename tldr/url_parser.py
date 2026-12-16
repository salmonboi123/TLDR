"""Parse and validate public GitHub repository links.

Accepted forms (scheme, "www." and trailing slash are all optional):
    github.com/owner/repo
    https://github.com/owner/repo.git
    https://github.com/owner/repo/tree/<branch>[/sub/path]
    https://github.com/owner/repo/blob/<branch>/path/to/file
    https://github.com/owner/repo/issues   (extra pages are ignored)
    git@github.com:owner/repo.git

Note: a branch name containing "/" (e.g. "feature/login") can't be told apart
from a sub-path from the URL alone. The parser takes the first segment after
/tree/ as the branch and keeps the rest in `subpath`; the fetch step can
resolve the real branch later via the GitHub API.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

GITHUB_HOSTS = {"github.com", "www.github.com"}

# GitHub usernames/orgs: 1-39 chars, letters/digits/hyphens,
# no leading/trailing hyphen, no double hyphens.
_OWNER_RE = re.compile(r"^(?!-)(?!.*--)[A-Za-z0-9-]{1,39}(?<!-)$")
# Repo names: 1-100 chars of letters, digits, ".", "_", "-".
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")

# Top-level GitHub pages that look like /<owner>/... but aren't users.
_RESERVED_OWNERS = {
    "about", "apps", "collections", "contact", "customer-stories", "enterprise",
    "events", "explore", "features", "login", "logout", "marketplace", "new",
    "notifications", "orgs", "organizations", "pricing", "pulls", "issues",
    "search", "security", "settings", "site", "sponsors", "topics", "trending",
}


class InvalidRepoURL(ValueError):
    """Raised when a link is not a valid public GitHub repository URL."""


@dataclass(frozen=True)
class RepoRef:
    owner: str
    repo: str
    branch: Optional[str] = None   # None -> use the repo's default branch
    subpath: Optional[str] = None  # folder/file inside the repo, if given

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"

    @property
    def clone_url(self) -> str:
        return f"https://github.com/{self.owner}/{self.repo}.git"

    @property
    def web_url(self) -> str:
        url = f"https://github.com/{self.owner}/{self.repo}"
        if self.branch:
            url += f"/tree/{self.branch}"
            if self.subpath:
                url += f"/{self.subpath}"
        return url


def parse_github_url(url: str) -> RepoRef:
    """Turn a GitHub link into a RepoRef, or raise InvalidRepoURL."""
    if not isinstance(url, str) or not url.strip():
        raise InvalidRepoURL("No URL given. Example: https://github.com/owner/repo")

    raw = url.strip()

    # SSH form: git@github.com:owner/repo.git
    ssh = re.match(r"^git@github\.com:(.+)$", raw)
    if ssh:
        path = ssh.group(1)
    else:
        if "://" not in raw:
            raw = "https://" + raw
        parsed = urlparse(raw)
        if parsed.scheme not in ("http", "https"):
            raise InvalidRepoURL(f"Unsupported scheme '{parsed.scheme}'. Use an https:// GitHub link.")
        host = (parsed.hostname or "").lower()
        if host not in GITHUB_HOSTS:
            raise InvalidRepoURL(
                f"'{host or raw}' is not GitHub. Only github.com links are supported, "
                "e.g. https://github.com/owner/repo"
            )
        path = parsed.path  # query string and #fragment are dropped

    parts = [p for p in path.split("/") if p]
    if len(parts) < 2:
        raise InvalidRepoURL(
            f"'{url}' doesn't point to a repository. Expected https://github.com/owner/repo"
        )

    owner, repo = parts[0], parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]

    if owner.lower() in _RESERVED_OWNERS:
        raise InvalidRepoURL(f"'/{owner}/...' is a GitHub page, not a repository.")
    if not _OWNER_RE.match(owner):
        raise InvalidRepoURL(f"'{owner}' is not a valid GitHub user or organization name.")
    if not _REPO_RE.match(repo) or repo in (".", ".."):
        raise InvalidRepoURL(f"'{repo}' is not a valid GitHub repository name.")

    branch = subpath = None
    rest = parts[2:]
    if rest and rest[0] in ("tree", "blob"):
        if len(rest) < 2:
            raise InvalidRepoURL(f"'{url}' has /{rest[0]}/ but no branch name after it.")
        branch = rest[1]
        if len(rest) > 2:
            subpath = "/".join(rest[2:])
    # Any other extra segments (/issues, /pulls, /actions, ...) are ignored.

    return RepoRef(owner=owner, repo=repo, branch=branch, subpath=subpath)
