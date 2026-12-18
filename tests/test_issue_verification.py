from unittest.mock import Mock

import pytest

from modules.github_api import (
    GitHubAPIClient, GitHubAPIError, GitHubNotFoundError,
)
from automation.daily_search import verify_matches


@pytest.fixture
def issue():
    return {
        "id": 123, "number": 7, "state": "open",
        "html_url": "https://github.com/example/project/issues/7",
        "repository_url": "https://api.github.com/repos/example/project",
    }


@pytest.fixture
def client():
    client = GitHubAPIClient()
    client.get_repo = Mock(return_value={
        "full_name": "example/project", "archived": False,
        "language": "Python",
    })
    client.get_issue = Mock()
    yield client
    client.close()


def test_verifies_live_issue_and_caches_repository(client, issue):
    client.get_issue.return_value = issue
    cache = {}
    assert client.verify_issue(issue, cache) == issue
    assert client.verify_issue(issue, cache) == issue
    client.get_repo.assert_called_once_with("example", "project")
    assert client.get_issue.call_count == 2
    assert cache[("example", "project")]["language"] == "Python"


@pytest.mark.parametrize("changes", [
    {"html_url": "https://github.com.evil.test/example/project/issues/7"},
    {"html_url": "http://github.com/example/project/issues/7"},
    {"html_url": "https://github.com/example/project/pull/7"},
    {"html_url": "https://github.com/example/project/issues/7?x=1"},
    {"html_url": None},
    {"number": 8},
    {"repository_url": "https://api.github.com/repos/other/project"},
    {"pull_request": {"url": "example"}},
])
def test_invalid_search_result_never_requested(client, issue, changes):
    assert client.verify_issue(dict(issue, **changes)) is None
    client.get_repo.assert_not_called()
    client.get_issue.assert_not_called()


@pytest.mark.parametrize("changes", [
    {"state": "closed"}, {"id": 999}, {"number": 8},
    {"pull_request": {} , "state": "closed"},
    {"html_url": "https://github.com/example/project/issues/8"},
])
def test_rejects_invalid_live_issue(client, issue, changes):
    client.get_issue.return_value = dict(issue, **changes)
    assert client.verify_issue(issue) is None


def test_archived_and_missing_repositories_are_skipped(client, issue):
    client.get_repo.return_value["archived"] = True
    assert client.verify_issue(issue) is None
    client.get_issue.assert_not_called()
    client.get_repo.side_effect = GitHubNotFoundError("404")
    assert client.verify_issue(issue) is None


def test_missing_issue_skipped_and_transport_failure_propagates(client, issue):
    client.get_issue.side_effect = GitHubNotFoundError("404")
    assert client.verify_issue(issue) is None
    client.get_issue.side_effect = GitHubAPIError("rate limit")
    with pytest.raises(GitHubAPIError, match="rate limit"):
        client.verify_issue(issue)


def test_verification_skips_invalid_and_respects_limit(monkeypatch, issue):
    from types import SimpleNamespace
    import automation.daily_search as daily

    match = SimpleNamespace(issue=issue)
    verified = SimpleNamespace(match_score=10)
    api = Mock()
    api.verify_issue.side_effect = [None, issue]
    monkeypatch.setattr(daily, "rank_issues", lambda items, profile: [verified])
    assert verify_matches(api, [match, match, match], 1) == [verified]
    assert api.verify_issue.call_count == 2
