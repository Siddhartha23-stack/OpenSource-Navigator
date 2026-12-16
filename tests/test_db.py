
import pytest

from database.models import Issue
from modules.contribution_tracker import ContributionTracker


@pytest.fixture
def tracker(tmp_path):
    db_path = str(tmp_path / "test_navigator.db")

    return ContributionTracker(
        user_id="test_user",
        db_path=db_path,
    )


@pytest.fixture
def sample_issue():
    return Issue(
        id=123456,
        title="Fix documentation bug",
        body="Documentation contains an incorrect example.",
        labels=["good first issue", "documentation"],
        language="Python",
        difficulty=2.0,
        url="https://github.com/example/repo/issues/1",
        repo_owner="example",
        repo_name="repo",
    )


def test_track_new_issue(tracker, sample_issue):
    result = tracker.track_issue(sample_issue)

    assert result is True

    status = tracker.get_status(sample_issue.id)

    assert status is not None
    assert status.status == "discovered"


def test_duplicate_tracking_does_not_reset_status(
    tracker, sample_issue
):
    tracker.track_issue(sample_issue)

    tracker.update_status(
        sample_issue.id,
        "in_progress",
        "Working on the fix",
    )

    result = tracker.track_issue(sample_issue)

    assert result is False

    status = tracker.get_status(sample_issue.id)

    assert status.status == "in_progress"
    assert status.notes == "Working on the fix"


def test_update_contribution_status(tracker, sample_issue):
    tracker.track_issue(sample_issue)

    tracker.update_status(
        sample_issue.id,
        "pr_submitted",
        "Pull request submitted",
    )

    status = tracker.get_status(sample_issue.id)

    assert status.status == "pr_submitted"
    assert status.notes == "Pull request submitted"


def test_invalid_status_is_rejected(tracker, sample_issue):
    tracker.track_issue(sample_issue)

    with pytest.raises(ValueError):
        tracker.update_status(
            sample_issue.id,
            "unknown_status",
        )


def test_get_issue(tracker, sample_issue):
    tracker.track_issue(sample_issue)

    stored_issue = tracker.get_issue(sample_issue.id)

    assert stored_issue is not None
    assert stored_issue.title == sample_issue.title
    assert stored_issue.repo_name == "repo"


def test_legacy_label_storage_is_read_without_eval():
    from database.db import _decode_labels
    assert _decode_labels("['bug', 'help wanted']") == ["bug", "help wanted"]


def test_json_label_storage_round_trips():
    from database.db import _decode_labels
    import json
    labels = [{"name": "good first issue"}, "documentation"]
    assert _decode_labels(json.dumps(labels)) == labels
