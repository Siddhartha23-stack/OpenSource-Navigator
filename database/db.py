"""SQLite persistence layer. Existing databases remain readable."""
import ast
import json
import sqlite3
from pathlib import Path
from typing import Any, List, Optional

from .models import ContributionStatus, Issue


def get_connection(db_path: str = "data/navigator.db") -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def init_db(db_path: str = "data/navigator.db") -> None:
    conn = get_connection(db_path)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS issues (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT,
                labels TEXT, language TEXT, difficulty REAL, url TEXT UNIQUE,
                repo_owner TEXT NOT NULL, repo_name TEXT NOT NULL,
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS contributions (
                user_id TEXT NOT NULL, issue_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'discovered', notes TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, issue_id),
                FOREIGN KEY (issue_id) REFERENCES issues(id)
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_contributions_user_status "
            "ON contributions(user_id, status)"
        )
        conn.commit()
    finally:
        conn.close()


def issue_exists(conn: sqlite3.Connection, issue_id: int) -> bool:
    return conn.execute(
        "SELECT 1 FROM issues WHERE id = ?", (issue_id,)
    ).fetchone() is not None


def insert_issue(conn: sqlite3.Connection, issue: Issue) -> None:
    data = issue.to_dict()
    conn.execute("""
        INSERT INTO issues
        (id,title,body,labels,language,difficulty,url,repo_owner,repo_name)
        VALUES (:id,:title,:body,:labels,:language,:difficulty,:url,:repo_owner,:repo_name)
        ON CONFLICT(id) DO UPDATE SET
          title=excluded.title, body=excluded.body, labels=excluded.labels,
          language=excluded.language, difficulty=excluded.difficulty,
          url=excluded.url, repo_owner=excluded.repo_owner,
          repo_name=excluded.repo_name
    """, data)


def update_contribution_status(
    conn: sqlite3.Connection, user_id: str, issue_id: int,
    status: str, notes: Optional[str] = None,
) -> None:
    if status not in ContributionStatus.STATUS_CHOICES:
        raise ValueError(f"Invalid status: {status}")
    conn.execute("""
        INSERT INTO contributions(user_id,issue_id,status,notes)
        VALUES(?,?,?,?)
        ON CONFLICT(user_id,issue_id) DO UPDATE SET
          status=excluded.status, notes=excluded.notes,
          updated_at=CURRENT_TIMESTAMP
    """, (user_id, issue_id, status, notes))


def _decode_labels(value: Optional[str]) -> List[Any]:
    if not value:
        return []
    try:
        decoded = json.loads(value)
        return decoded if isinstance(decoded, list) else []
    except (json.JSONDecodeError, TypeError):
        # Backward compatibility for earlier databases that stored repr(list).
        try:
            decoded = ast.literal_eval(value)
            return decoded if isinstance(decoded, list) else []
        except (ValueError, SyntaxError):
            return []


def _issue_from_row(row: sqlite3.Row) -> Issue:
    return Issue(
        id=row["id"], title=row["title"], body=row["body"],
        labels=_decode_labels(row["labels"]), language=row["language"],
        difficulty=row["difficulty"], url=row["url"],
        repo_owner=row["repo_owner"], repo_name=row["repo_name"],
    )


def get_issue(conn: sqlite3.Connection, issue_id: int) -> Optional[Issue]:
    row = conn.execute(
        "SELECT * FROM issues WHERE id = ?", (issue_id,)
    ).fetchone()
    return _issue_from_row(row) if row else None


def get_contribution_status(
    conn: sqlite3.Connection, user_id: str, issue_id: int
) -> Optional[ContributionStatus]:
    row = conn.execute("""
        SELECT * FROM contributions WHERE user_id=? AND issue_id=?
    """, (user_id, issue_id)).fetchone()
    if not row:
        return None
    return ContributionStatus(
        user_id=row["user_id"], issue_id=row["issue_id"],
        status=row["status"], notes=row["notes"],
    )


def get_issues_by_language(
    conn: sqlite3.Connection, language: str
) -> List[Issue]:
    rows = conn.execute(
        "SELECT * FROM issues WHERE lower(language)=lower(?)", (language,)
    ).fetchall()
    return [_issue_from_row(row) for row in rows]


def get_issues_by_difficulty_range(
    conn: sqlite3.Connection, min_difficulty: Optional[float] = None,
    max_difficulty: Optional[float] = None,
) -> List[Issue]:
    query, params = "SELECT * FROM issues WHERE 1=1", []
    if min_difficulty is not None:
        query += " AND difficulty >= ?"
        params.append(min_difficulty)
    if max_difficulty is not None:
        query += " AND difficulty <= ?"
        params.append(max_difficulty)
    rows = conn.execute(query, params).fetchall()
    return [_issue_from_row(row) for row in rows]
