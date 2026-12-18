"""Persist notified public GitHub issue IDs without storing email credentials."""
from pathlib import Path


class SeenFileTracker:
    def __init__(self, path):
        self.path = Path(path)
        self.ids = set()
        if self.path.exists():
            self.ids = {int(line) for line in self.path.read_text().splitlines()
                        if line.strip()}

    def get_status(self, issue_id):
        return True if int(issue_id) in self.ids else None

    def track_issue(self, issue):
        if issue.id in self.ids:
            return False
        self.ids.add(issue.id)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text("".join(f"{id_}\n" for id_ in sorted(self.ids)))
        temporary.replace(self.path)
        return True
