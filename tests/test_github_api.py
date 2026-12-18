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


def test_invalid_token_retries_public_request(monkeypatch):
    from unittest.mock import Mock

    rejected = Mock(status_code=401, headers={})
    success = Mock(status_code=200, headers={})
    client = GitHubAPIClient(token="test-token")
    monkeypatch.setattr(client, "_pace_request", lambda: None)
    client.session.request = Mock(side_effect=[rejected, success])
    assert client._request("GET", "https://api.github.com") is success
    assert client.token is None
    assert "Authorization" not in client.session.headers
    assert client.session.request.call_count == 2
    client.close()


def test_server_errors_retry_then_fail(monkeypatch):
    from unittest.mock import Mock
    import modules.github_api as api

    client = GitHubAPIClient()
    monkeypatch.setattr(client, "_pace_request", lambda: None)
    monkeypatch.setattr(api.time, "sleep", lambda seconds: None)
    response = Mock(status_code=503, headers={}, text="Unavailable")
    response.json.return_value = {"message": "Unavailable"}
    client.session.request = Mock(return_value=response)
    with pytest.raises(GitHubAPIError, match="503"):
        client._request("GET", "https://api.github.com")
    assert client.session.request.call_count == 3
    client.close()


def test_primary_rate_limit_uses_reset_or_reports_missing_reset(monkeypatch):
    from unittest.mock import Mock
    import modules.github_api as api

    client = GitHubAPIClient()
    monkeypatch.setattr(api.time, "time", lambda: 100)
    response = Mock(status_code=403, headers={
        "X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "110",
    })
    assert client._rate_limit_wait(response, 0) == (11, "primary reset")
    response.headers.pop("X-RateLimit-Reset")
    with pytest.raises(GitHubAPIError, match="reset time"):
        client._rate_limit_wait(response, 0)
    client.close()
