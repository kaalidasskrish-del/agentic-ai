"""Validate GitHub repository references for clone/import."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

_GITHUB_SSH = re.compile(r"^git@github\.com:(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+?)(?:\.git)?$")
_GITHUB_HTTPS = re.compile(
    r"^https://github\.com/(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+?)(?:\.git)?(?:/)?$"
)


class GitHubUrlError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class GitHubRepoRef:
    owner: str
    repo: str
    branch: str | None = None
    commit_sha: str | None = None

    @property
    def clone_url(self) -> str:
        return f"https://github.com/{self.owner}/{self.repo}.git"

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"


def parse_github_repository(url_or_slug: str, *, branch: str | None = None) -> GitHubRepoRef:
    value = url_or_slug.strip()
    if "/" in value and "://" not in value and "@" not in value:
        owner, repo = value.split("/", 1)
        return GitHubRepoRef(owner=owner, repo=repo.removesuffix(".git"), branch=branch)

    ssh = _GITHUB_SSH.match(value)
    if ssh:
        return GitHubRepoRef(
            owner=ssh.group("owner"), repo=ssh.group("repo"), branch=branch
        )

    https = _GITHUB_HTTPS.match(value)
    if https:
        return GitHubRepoRef(
            owner=https.group("owner"), repo=https.group("repo"), branch=branch
        )

    parsed = urlparse(value)
    if parsed.scheme in {"http", "https", "git", "ssh"}:
        host = parsed.hostname or ""
        if host not in {"github.com", "www.github.com"}:
            raise GitHubUrlError(
                "github_host_forbidden",
                "Only github.com repositories are supported.",
            )
        if parsed.scheme == "file" or host in {"localhost", "127.0.0.1"}:
            raise GitHubUrlError("github_ssrf_blocked", "Local or file URLs are not allowed.")

    raise GitHubUrlError("github_invalid_url", "Repository URL or slug is invalid.")