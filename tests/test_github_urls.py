import pytest

from softwaretestpilot_shared.github_urls import GitHubUrlError, parse_github_repository


def test_parse_slug() -> None:
    ref = parse_github_repository("acme/checkout", branch="main")
    assert ref.full_name == "acme/checkout"
    assert ref.branch == "main"


def test_rejects_unknown_host() -> None:
    with pytest.raises(GitHubUrlError):
        parse_github_repository("https://gitlab.com/acme/repo")
