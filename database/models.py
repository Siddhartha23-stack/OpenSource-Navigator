"""Data models for OpenSource Navigator."""
from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional


class Issue:
    """GitHub issue persisted for contribution tracking."""

    def __init__(
        self, id: int, title: str, body: Optional[str] = None,
        labels: Optional[List[Any]] = None, language: Optional[str] = None,
        difficulty: Optional[float] = None, url: str = "",
        repo_owner: str = "", repo_name: str = "",
    ):
        self.id = int(id)
        self.title = title or ""
        self.body = body or ""
        self.labels = labels or []
        self.language = language
        self.difficulty = difficulty
        self.url = url or ""
        self.repo_owner = repo_owner or ""
        self.repo_name = repo_name or ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "title": self.title, "body": self.body,
            "labels": json.dumps(self.labels, ensure_ascii=False),
            "language": self.language, "difficulty": self.difficulty,
            "url": self.url, "repo_owner": self.repo_owner,
            "repo_name": self.repo_name,
        }


class ContributionStatus:
    """Contribution progress state for a user and issue."""
    STATUS_CHOICES = [
        "discovered", "shortlisted", "in_progress", "pr_submitted",
        "changes_requested", "merged", "closed",
    ]

    def __init__(
        self, user_id: str, issue_id: int, status: str = "discovered",
        notes: Optional[str] = None, updated_at: Optional[datetime] = None,
    ):
        self.user_id = user_id
        self.issue_id = int(issue_id)
        self.status = status
        self.notes = notes
        self.updated_at = updated_at or datetime.now(timezone.utc)

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        if value not in self.STATUS_CHOICES:
            raise ValueError(
                f"Invalid status: {value}. Must be one of: "
                f"{', '.join(self.STATUS_CHOICES)}"
            )
        self._status = value

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id, "issue_id": self.issue_id,
            "status": self.status, "notes": self.notes,
            "updated_at": self.updated_at.isoformat(),
        }
