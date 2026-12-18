from database.models import Issue
from modules.seen_file_tracker import SeenFileTracker


def test_notification_history_survives_new_run(tmp_path):
    path = tmp_path / "state" / "seen-ids.txt"
    tracker = SeenFileTracker(path)
    issue = Issue(id=123, title="Example")
    assert tracker.get_status(123) is None
    assert tracker.track_issue(issue)
    restored = SeenFileTracker(path)
    assert restored.get_status(123)
    assert not restored.track_issue(issue)
    assert path.read_text().strip() == "123"
