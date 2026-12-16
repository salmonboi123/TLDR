import pytest

from tldr.url_parser import InvalidRepoURL, RepoRef, parse_github_url


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://github.com/torvalds/linux", RepoRef("torvalds", "linux")),
        ("http://github.com/torvalds/linux/", RepoRef("torvalds", "linux")),
        ("github.com/torvalds/linux", RepoRef("torvalds", "linux")),
        ("www.github.com/torvalds/linux", RepoRef("torvalds", "linux")),
        ("https://github.com/torvalds/linux.git", RepoRef("torvalds", "linux")),
        ("git@github.com:torvalds/linux.git", RepoRef("torvalds", "linux")),
        ("  https://github.com/psf/requests  ", RepoRef("psf", "requests")),
        ("https://github.com/psf/requests?tab=readme#top", RepoRef("psf", "requests")),
        ("https://github.com/psf/requests/issues", RepoRef("psf", "requests")),
        ("https://github.com/owner/repo/tree/dev", RepoRef("owner", "repo", "dev")),
        ("https://github.com/owner/repo/tree/dev/src/core",
         RepoRef("owner", "repo", "dev", "src/core")),
        ("https://github.com/owner/repo/blob/main/README.md",
         RepoRef("owner", "repo", "main", "README.md")),
        ("https://github.com/my-org/my.repo_name-2", RepoRef("my-org", "my.repo_name-2")),
    ],
)
def test_valid_urls(url, expected):
    assert parse_github_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "https://gitlab.com/owner/repo",
        "https://github.com",
        "https://github.com/owner",
        "https://github.com/settings/profile",
        "https://github.com/-bad/repo",
        "https://github.com/bad--name/repo",
        "https://github.com/owner/bad%20name",
        "https://github.com/owner/repo/tree",
        "ftp://github.com/owner/repo",
        "not a url at all",
    ],
)
def test_invalid_urls(url):
    with pytest.raises(InvalidRepoURL):
        parse_github_url(url)


def test_urls_helpers():
    ref = parse_github_url("https://github.com/owner/repo/tree/dev/src")
    assert ref.full_name == "owner/repo"
    assert ref.clone_url == "https://github.com/owner/repo.git"
    assert ref.web_url == "https://github.com/owner/repo/tree/dev/src"
