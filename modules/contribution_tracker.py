"""Contribution progress tracking."""
from typing import Optional

from database.db import (
    get_connection, init_db, issue_exists, insert_issue,
    update_contribution_status, get_issue, get_contribution_status,
)
from database.models import ContributionStatus, Issue


class ContributionTracker:
    def __init__(self, user_id: str, db_path: str = "data/navigator.db"):
        if not user_id or not user_id.strip():
            raise ValueError("user_id cannot be empty")
        self.user_id = user_id.strip()
        self.db_path = db_path
        init_db(self.db_path)

    def track_issue(self, issue: Issue) -> bool:
        conn = get_connection(self.db_path)
        try:
            if not issue_exists(conn, issue.id):
                insert_issue(conn, issue)
            existing = get_contribution_status(conn, self.user_id, issue.id)
            if existing is not None:
                return False
            update_contribution_status(conn, self.user_id, issue.id, "discovered")
            conn.commit()
            return True
        finally:
            conn.close()

    def update_status(
        self, issue_id: int, status: str, notes: Optional[str] = None
    ) -> None:
        if status not in ContributionStatus.STATUS_CHOICES:
            raise ValueError(
                f"Invalid status: {status}. "
                f"Allowed statuses: {ContributionStatus.STATUS_CHOICES}"
            )
        conn = get_connection(self.db_path)
        try:
            if not issue_exists(conn, issue_id):
                raise ValueError(f"Issue {issue_id} does not exist")
            update_contribution_status(
                conn, self.user_id, issue_id, status, notes
            )
            conn.commit()
        finally:
            conn.close()

    def get_status(self, issue_id: int) -> Optional[ContributionStatus]:
        conn = get_connection(self.db_path)
        try:
            return get_contribution_status(conn, self.user_id, issue_id)
        finally:
            conn.close()

    def get_issue(self, issue_id: int) -> Optional[Issue]:
        conn = get_connection(self.db_path)
        try:
            return get_issue(conn, issue_id)
        finally:
            conn.close()
