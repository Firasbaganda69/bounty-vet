"""Minimal read-only GitHub REST client.

Authentication is optional: set GITHUB_TOKEN to lift the unauthenticated rate
limits (10 search requests/min, 60 core requests/hour). The token is never
logged or printed.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
ISSUE_RE = re.compile(r"^https?://github\.com/([^/]+)/([^/]+)/(?:issues|pull)/(\d+)/?(?:[?#].*)?$")


class RateLimited(RuntimeError):
    pass


class GitHubClient:
    """Small wrapper around the public REST API with an injectable transport."""

    def __init__(self, token: str | None = None, transport=None, timeout: int = 20):
        self.token = token or os.environ.get("GITHUB_TOKEN") or ""
        self._transport = transport or self._http_get
        self.timeout = timeout
        self.requests = 0

    # -- transport ---------------------------------------------------------
    def _http_get(self, url: str) -> tuple[int, dict, str]:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "bounty-vet/0.1 (+https://github.com/)",
                "Accept": "application/vnd.github+json",
            },
        )
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers or {}), e.read().decode("utf-8", "replace")

    def get(self, path: str, **params) -> dict:
        url = path if path.startswith("http") else API + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        status, headers, body = self._transport(url)
        self.requests += 1
        if status == 403 and headers.get("X-RateLimit-Remaining") == "0":
            raise RateLimited("GitHub rate limit exhausted; set GITHUB_TOKEN or wait")
        if status == 404:
            raise LookupError(f"not found: {url}")
        if status >= 400:
            raise RuntimeError(f"HTTP {status} for {url}: {body[:200]}")
        return json.loads(body)

    def get_text(self, url: str) -> str:
        status, _headers, body = self._transport(url)
        self.requests += 1
        if status >= 400:
            raise LookupError(f"HTTP {status} for {url}")
        return body

    # -- endpoints ---------------------------------------------------------
    def issue(self, owner: str, repo: str, number: int) -> dict:
        return self.get(f"/repos/{owner}/{repo}/issues/{number}")

    def repository(self, owner: str, repo: str) -> dict:
        return self.get(f"/repos/{owner}/{repo}")

    def search_issues(self, q: str, per_page: int = 10, sort: str = "created") -> dict:
        return self.get("/search/issues", q=q, per_page=per_page, sort=sort, order="desc")

    def issue_comments(self, owner: str, repo: str, number: int, per_page: int = 100) -> list:
        return self.get(f"/repos/{owner}/{repo}/issues/{number}/comments", per_page=per_page)

    def claiming_pulls(self, owner: str, repo: str, number: int) -> int:
        """Count open/merged PRs that mention this issue as a claim."""
        q = f'repo:{owner}/{repo} is:pr "claim #{number}"'
        try:
            data = self.search_issues(q, per_page=1)
            return int(data.get("total_count", 0))
        except RateLimited:
            raise
        except Exception:  # noqa: BLE001 - search syntax varies; absence is fine
            return 0

    def raw_file(self, owner: str, repo: str, branch: str, path: str) -> str | None:
        url = f"{RAW}/{owner}/{repo}/{branch}/{path}"
        try:
            return self.get_text(url)
        except Exception:  # noqa: BLE001 - optional document
            return None


def parse_issue_url(url: str) -> tuple[str, str, int]:
    m = ISSUE_RE.match(url.strip())
    if not m:
        raise ValueError(
            "expected a GitHub issue URL like https://github.com/owner/repo/issues/123"
        )
    owner, repo, number = m.group(1), m.group(2), int(m.group(3))
    return owner, repo, number
