"""Discover open issues across all domains and optionally email one daily digest."""
import argparse
import logging
import os
import sys
from typing import Any, Dict

from config import (
    GITHUB_TOKEN, DEFAULT_PER_PAGE, MAX_SEARCH_PAGES,
    MIN_RECOMMENDATION_SCORE, MAX_EMAIL_ISSUES, DATABASE_PATH, USER_ID,
)
from automation.user_profile import MY_SKILLS
from database.models import Issue
from modules.contribution_tracker import ContributionTracker
from modules.seen_file_tracker import SeenFileTracker
from modules.email_notifier import EmailNotifier
from modules.github_api import GitHubAPIClient, GitHubAPIError
from modules.issue_finder import rank_issues, suggested_skills

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

# Deliberately domain- and language-independent. Queries overlap; IDs are deduplicated.
SEARCH_QUERIES = [
    'is:issue is:open label:"good first issue"',
    'is:issue is:open label:"help wanted"',
    'is:issue is:open label:"bug"',
    'is:issue is:open label:"enhancement"',
    'is:issue is:open label:"documentation"',
    "is:issue is:open",
]


def collect_issues(client: Any):
    """Search multiple open-issue categories without restricting repository language."""
    collected: Dict[int, Any] = {}
    requests_made = 0

    for query in SEARCH_QUERIES:
        print(f"\nSearching GitHub: {query}")
        for page in range(1, MAX_SEARCH_PAGES + 1):
            response = client.search_issues(
                query=query, page=page, per_page=DEFAULT_PER_PAGE,
                sort="updated", order="desc",
            )
            requests_made += 1
            items = response.get("items") or []
            total = int(response.get("total_count") or 0)
            if not items:
                break

            for match in rank_issues(items, MY_SKILLS):
                issue_id = match.issue.get("id")
                if issue_id is None or match.issue.get("pull_request"):
                    continue
                previous = collected.get(int(issue_id))
                if previous is None or match.match_score > previous.match_score:
                    collected[int(issue_id)] = match

            if len(items) < DEFAULT_PER_PAGE or page * DEFAULT_PER_PAGE >= total:
                break

    ranked = sorted(
        collected.values(),
        key=lambda item: (
            -item.match_score, -item.technical_relevance,
            item.difficulty if item.difficulty is not None else 5,
        ),
    )
    print(f"\nGitHub search requests made: {requests_made}")
    return ranked


def verify_matches(client, matches, limit, min_score=None):
    """Verify shortlisted issues against live GitHub data before presenting them."""
    repositories = {}
    if min_score is None:
        min_score = MIN_RECOMMENDATION_SCORE
    verified = []
    for match in matches:
        live = client.verify_issue(match.issue, repositories)
        if live is None:
            continue
        refreshed = rank_issues([live], MY_SKILLS)
        if refreshed and refreshed[0].match_score >= min_score:
            repo_url = live.get("repository_url") or ""
            parts = repo_url.rstrip("/").split("/")
            if len(parts) >= 2:
                metadata = repositories.get((parts[-2].lower(), parts[-1].lower()))
                if isinstance(metadata, dict):
                    refreshed[0].issue = dict(live, repository_language=metadata.get("language"))
            verified.append(refreshed[0])
        if len(verified) >= limit:
            break
    return verified


def _repository_details(data: Dict[str, Any]):
    api_url = data.get("repository_url") or ""
    parts = api_url.rstrip("/").split("/")
    owner = parts[-2] if len(parts) >= 2 else ""
    repo = parts[-1] if parts else ""
    return owner, repo, api_url.replace(
        "https://api.github.com/repos/", "https://github.com/"
    )


def convert_to_issue(match):
    data = match.issue
    owner, repo, _ = _repository_details(data)
    return Issue(
        id=data["id"], title=data.get("title", ""),
        body=data.get("body") or "", labels=data.get("labels", []),
        language=None, difficulty=match.difficulty,
        url=data.get("html_url", ""), repo_owner=owner, repo_name=repo,
    )


def build_email_data(match):
    data = match.issue
    owner, repo, repo_html_url = _repository_details(data)
    return {
        "id": data.get("id"),
        "title": data.get("title", ""),
        "body": data.get("body") or "",
        "labels": data.get("labels", []),
        "url": data.get("html_url", ""),
        "repository": f"{owner}/{repo}".strip("/"),
        "repository_html_url": repo_html_url,
        "created_at": data.get("created_at"),
        "updated_at": data.get("updated_at"),
        "comments": data.get("comments", 0),
        "author": (data.get("user") or {}).get("login"),
        "match_score": match.match_score,
        "technical_relevance": match.technical_relevance,
        "career_relevance": match.career_relevance,
        "contribution_accessibility": match.contribution_accessibility,
        "issue_quality": match.issue_quality,
        "difficulty": match.difficulty,
        "level": match.level,
        "matching_languages": match.matching_languages,
        "learning_skills": match.learning_skills,
        "suggested_skills": suggested_skills(data),
        "reasons": match.reasons,
    }


def print_match(match, index: int) -> None:
    data = match.issue
    owner, repo, _ = _repository_details(data)
    print("\n" + "-" * 76)
    print(f"{index}. {data.get('title', 'Untitled issue')}")
    print(f"Repository: {owner}/{repo}")
    print(f"Overall score: {match.match_score}/10")
    print(f"Existing-skill relevance: {match.technical_relevance}/10")
    print(f"Interest alignment: {match.career_relevance}/10")
    print(f"Accessibility: {match.contribution_accessibility}/10")
    print(f"Issue information quality: {match.issue_quality}/10")
    print(f"Level: {match.level} | Difficulty: {match.difficulty}/10")
    print("Potential skills to investigate: " +
          (", ".join(match.learning_skills) or "Not confidently detected"))
    print("Why selected:")
    for reason in match.reasons[:6]:
        print(f"  - {reason}")
    print(f"Issue: {data.get('html_url', '')}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Find open-source contribution opportunities across all domains."
    )
    parser.add_argument(
        "--send-email", action="store_true",
        help="Send one digest email and track the issues included in it.",
    )
    parser.add_argument(
        "--limit", type=int, default=MAX_EMAIL_ISSUES,
        help=f"Maximum issues to display/email (default: {MAX_EMAIL_ISSUES}).",
    )
    args = parser.parse_args(argv)
    limit = max(1, min(args.limit, 100))

    if args.send_email and not EmailNotifier.is_configured():
        print("SMTP is not configured. Set the SMTP variables in your .env file.")
        return 2

    print("=" * 76)
    print("OPEN SOURCE NAVIGATOR — DOMAIN-INDEPENDENT DISCOVERY")
    print("=" * 76)
    print("Mode:", "EMAIL DIGEST" if args.send_email else "DRY RUN")
    print("Search scope: all repository languages and domains")
    print("Your skills are ranking signals, not eligibility requirements.")
    print("User ID:", USER_ID)

    try:
        with GitHubAPIClient(token=GITHUB_TOKEN) as client:
            matches = collect_issues(client)
    except GitHubAPIError as exc:
        logging.error("Discovery failed: %s", exc)
        return 1
    except Exception as exc:
        logging.exception("Discovery failed; no email will be sent.")
        print(f"\nSearch failed: {exc}")
        return 1

    print(f"\nDiscovered opportunities: {len(matches)}")

    tracker = None
    if args.send_email:
        seen_file = os.getenv("NAVIGATOR_SEEN_FILE")
        tracker = (SeenFileTracker(seen_file) if seen_file
                   else ContributionTracker(USER_ID, DATABASE_PATH))
    new_matches = []
    if tracker is not None:
        for match in matches:
            if tracker.get_status(int(match.issue["id"])) is None:
                new_matches.append(match)
    else:
        new_matches = matches

    qualified = [m for m in new_matches if m.match_score >= MIN_RECOMMENDATION_SCORE]
    learning_mode = False
    try:
        with GitHubAPIClient(token=GITHUB_TOKEN) as client:
            selected = verify_matches(client, qualified, limit)
            if not selected:
                learning_mode = True
                unseen_ids = {m.issue["id"] for m in new_matches}
                alternatives = sorted(matches, key=lambda m: m.issue["id"] not in unseen_ids)
                selected = verify_matches(client, alternatives, min(limit, 5), min_score=0)
    except GitHubAPIError as exc:
        logging.error("Verification failed: %s", exc)
        return 1
    except Exception as exc:
        logging.exception("Verification failed; no email will be sent.")
        print(f"Verification failed: {exc}")
        return 1
    if not selected:
        print("No live, open issues passed verification.")
        if args.send_email:
            return 0 if EmailNotifier.notify_digest([], learning_mode=True) else 1
        return 0
    for index, match in enumerate(selected, start=1):
        print_match(match, index)

    if not args.send_email:
        print("\nDRY RUN: no email sent and no database records changed.")
        print("Use --send-email only after configuring and testing SMTP.")
        return 0

    digest = [build_email_data(match) for match in selected]
    if learning_mode:
        for item in digest:
            item["learning_mode"] = True
    if not EmailNotifier.notify_digest(digest, learning_mode=learning_mode):
        print("\nEmail delivery failed. These issues were not marked as notified.")
        return 1

    tracked = 0
    for match in selected:
        if tracker.track_issue(convert_to_issue(match)):
            tracked += 1
    print(f"\nDigest sent successfully. {tracked} new issues saved to the tracker.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
