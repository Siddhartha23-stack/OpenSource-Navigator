"""Tests for GitHub API client."""

import pytest
from modules.github_api import GitHubAPIClient, GitHubAPIError


def test_client_initialization_with_token():
    """Client works with provided token."""
    client = GitHubAPIClient(token="test-token")
    assert client.token == "test-token"


def test_client_initialization_without_token():
    """Client works without token (unauthenticated)."""
    client = GitHubAPIClient()
    assert client.token is None


def test_client_accept_header():
    """Client sets correct Accept header."""
    client = GitHubAPIClient()
    assert client.session.headers["Accept"] == "application/vnd.github.v3+json"


def test_github_api_error_is_exception():
    """GitHubAPIError is an Exception subclass."""
    assert issubclass(GitHubAPIError, Exception)


def test_github_api_error_catch():
    """GitHubAPIError can be raised and caught."""
    try:
        raise GitHubAPIError("test error")
    except GitHubAPIError as e:
        assert str(e) == "test error"


def test_parse_issue_query_language():
    """Parse query with language filter."""
    client = GitHubAPIClient()
    result = client.parse_issue_query(language="python")
    assert "python" in result


def test_parse_issue_query_labels():
    """Parse query with labels."""
    client = GitHubAPIClient()
    result = client.parse_issue_query(labels=["bug", "help wanted"])
    assert "bug" in result


def test_parse_issue_query_difficulty():
    """Parse query with difficulty."""
    client = GitHubAPIClient()
    result = client.parse_issue_query(difficulty="beginner")
    assert "good first issue" in result

def test_client_keeps_legacy_accept_header():
    client = GitHubAPIClient()
    assert client.session.headers["Accept"] == "application/vnd.github.v3+json"


def test_secondary_rate_limit_uses_exponential_backoff(monkeypatch):
    from modules.github_api import GitHubAPIClient
    class FakeResponse:
        status_code = 403
        headers = {}
        text = "You have exceeded a secondary rate limit."
        def json(self):
            return {"message": self.text}
    client = GitHubAPIClient()
    assert client._is_rate_limit_error(FakeResponse())
    wait, reason = client._rate_limit_wait(FakeResponse(), 0)
    assert wait == 60
    assert "secondary" in reason
