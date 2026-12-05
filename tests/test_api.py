import json
import unittest

from bountyvet.api import GitHubClient, parse_issue_url

ISSUE = {
    "title": "Crash on empty CSV",
    "state": "open",
    "body": "Pays via Opire. $120.",
    "created_at": "2026-12-04T10:00:00Z",
    "updated_at": "2026-12-05T09:00:00Z",
    "labels": [{"name": "bounty"}],
}
REPO = {
    "stargazers_count": 900,
    "created_at": "2023-01-01T00:00:00Z",
    "archived": False,
    "description": "CSV tool",
    "default_branch": "main",
}
SEARCH = {"total_count": 2}
README = "# csv tool"


class FakeTransport:
    """Serves canned responses by URL suffix, records calls."""

    def __init__(self):
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        if url.endswith("/issues/3"):
            return 200, {}, json.dumps(ISSUE)
        if url.endswith("/repos/acme/csv"):
            return 200, {}, json.dumps(REPO)
        if "/search/issues" in url:
            return 200, {}, json.dumps(SEARCH)
        if url.endswith("README.md"):
            return 200, {}, README
        return 404, {}, "{}"


class ApiTests(unittest.TestCase):
    def test_parse_issue_url(self):
        self.assertEqual(parse_issue_url("https://github.com/acme/csv/issues/3"), ("acme", "csv", 3))

    def test_parse_rejects_non_issue(self):
        with self.assertRaises(ValueError):
            parse_issue_url("https://github.com/acme/csv")

    def test_client_uses_transport_without_token(self):
        transport = FakeTransport()
        client = GitHubClient(token="", transport=transport)
        issue = client.issue("acme", "csv", 3)
        self.assertEqual(issue["state"], "open")
        self.assertGreaterEqual(client.requests, 1)

    def test_claiming_pulls_counts(self):
        client = GitHubClient(token="", transport=FakeTransport())
        self.assertEqual(client.claiming_pulls("acme", "csv", 3), 2)

    def test_raw_file_missing_returns_none(self):
        client = GitHubClient(token="", transport=FakeTransport())
        self.assertIsNone(client.raw_file("acme", "csv", "main", "CONTRIBUTING.md"))


if __name__ == "__main__":
    unittest.main()
