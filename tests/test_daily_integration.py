from unittest.mock import MagicMock

import automation.daily_search as daily
from modules.contribution_tracker import ContributionTracker
from modules.issue_finder import rank_issues


def test_dry_run_and_digest_repeat(monkeypatch, tmp_path):
    item = {
        "id": 12345, "number": 1, "state": "open",
        "title": "Fix Python documentation example",
        "body": "Update the Python example and add tests. " * 10,
        "labels": [{"name": "good first issue"}],
        "html_url": "https://github.com/example/project/issues/1",
        "repository_url": "https://api.github.com/repos/example/project",
    }
    matches = rank_issues([item], daily.MY_SKILLS)
    db = tmp_path / "navigator.db"
    api = MagicMock()
    api.__enter__.return_value = api
    api.verify_issue.return_value = item
    monkeypatch.setattr(daily, "GitHubAPIClient", lambda **kwargs: api)
    monkeypatch.setattr(daily, "collect_issues", lambda client: matches)
    monkeypatch.setattr(daily, "DATABASE_PATH", str(db))
    monkeypatch.setattr(daily, "MIN_RECOMMENDATION_SCORE", 0)
    monkeypatch.setattr(daily.EmailNotifier, "is_configured", lambda: True)
    send = MagicMock(return_value=True)
    monkeypatch.setattr(daily.EmailNotifier, "notify_digest", send)

    assert daily.main([]) == 0
    assert not db.exists()
    send.assert_not_called()

    send.return_value = False
    assert daily.main(["--send-email"]) == 1
    tracker = ContributionTracker(daily.USER_ID, str(db))
    assert tracker.get_status(item["id"]) is None

    send.return_value = True
    assert daily.main(["--send-email"]) == 0
    assert tracker.get_status(item["id"]).status == "discovered"
    assert daily.main(["--send-email"]) == 0
    assert send.call_count == 3
    args, kwargs = send.call_args
    assert kwargs["learning_mode"] is True
    assert args[0][0]["learning_mode"] is True
    assert "Python" in args[0][0]["suggested_skills"]
    assert tracker.get_status(item["id"]).status == "discovered"


def test_no_verified_issues_sends_status(monkeypatch, tmp_path):
    api = MagicMock()
    api.__enter__.return_value = api
    monkeypatch.setattr(daily, "GitHubAPIClient", lambda **kwargs: api)
    monkeypatch.setattr(daily, "collect_issues", lambda client: [])
    monkeypatch.setattr(daily, "DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(daily.EmailNotifier, "is_configured", lambda: True)
    send = MagicMock(return_value=True)
    monkeypatch.setattr(daily.EmailNotifier, "notify_digest", send)
    assert daily.main(["--send-email"]) == 0
    send.assert_called_once_with([], learning_mode=True)
