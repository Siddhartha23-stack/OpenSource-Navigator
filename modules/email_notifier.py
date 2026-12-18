"""Send one useful daily digest of newly discovered opportunities."""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


class EmailNotifier:
    @staticmethod
    def is_configured() -> bool:
        required = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD")
        return all(os.getenv(key) for key in required)

    @staticmethod
    def _labels(issue: Dict[str, Any]) -> List[str]:
        result = []
        for item in issue.get("labels") or []:
            value = item.get("name", "") if isinstance(item, dict) else str(item)
            if value:
                result.append(value)
        return result

    @staticmethod
    def _generate_approach(issue: Dict[str, Any]) -> str:
        """Produce a cautious, issue-specific starting plan from supplied text."""
        title = str(issue.get("title") or "").lower()
        labels = {x.lower() for x in EmailNotifier._labels(issue)}
        if "bug" in labels or any(x in title for x in ("fix", "crash", "error", "broken")):
            first = "Reproduce the reported behaviour and record the expected versus actual result."
        elif "documentation" in labels or any(x in title for x in ("docs", "documentation", "readme")):
            first = "Locate the relevant documentation and compare it with the current project behaviour."
        elif any(x in title for x in ("add", "implement", "support", "feature")):
            first = "Clarify the requested behaviour and identify the existing component or API that should be extended."
        else:
            first = "Translate the issue description into a small, testable problem statement."

        return "\n".join([
            "1. " + first,
            "2. Read the repository README and CONTRIBUTING guide (if present); check issue comments for maintainer clarifications.",
            "3. Search the repository for the component, function, or terminology named in the issue. Do not assume file paths before inspecting the code.",
            "4. Reproduce the current behaviour, then implement the smallest change consistent with project conventions.",
            "5. Run relevant tests and add a regression test where appropriate.",
            "6. Open a focused pull request that links this issue and explains the change and test results.",
            "",
            "This is a suggested starting workflow inferred from the issue text, not a verified implementation plan. Confirm scope with maintainers before coding.",
        ])

    @staticmethod
    def _format_issue(item: Dict[str, Any], index: int) -> str:
        title = item.get("title") or "Untitled issue"
        repo = item.get("repository") or "Repository not identified"
        url = item.get("url") or "No issue URL returned"
        repo_url = item.get("repository_html_url") or ""
        body = (item.get("body") or "").strip()
        if len(body) > 1800:
            body = body[:1800].rstrip() + "\n[Issue description truncated; open the issue for the full text.]"
        labels = EmailNotifier._labels(item)
        skills = item.get("learning_skills") or []
        matching = item.get("matching_languages") or []
        reasons = item.get("reasons") or []
        return "\n".join([
            f"{index}. {title}",
            f"Suggestion type: {'Learning opportunity, possibly previously sent' if item.get('learning_mode') else 'New recommendation'}",
            f"Repository: {repo}",
            f"Repository link: {repo_url or 'See issue link'}",
            f"Issue link: {url}",
            f"Labels: {', '.join(labels) if labels else 'None returned'}",
            f"Author: {item.get('author') or 'Not returned'}",
            f"Opened: {item.get('created_at') or 'Not returned'}",
            f"Last updated: {item.get('updated_at') or 'Not returned'}",
            f"Comments: {item.get('comments', 'Not returned')}",
            f"Estimated level: {item.get('level', 'unclassified')}",
            f"Estimated difficulty: {item.get('difficulty', 'unknown')}/10 (heuristic)",
            f"Overall ranking: {item.get('match_score', 'n/a')}/10 (heuristic)",
            f"Existing skills detected: {', '.join(matching) if matching else 'No direct match detected'}",
            f"Potential new technologies to investigate: {', '.join(skills) if skills else 'Not confidently identified from issue text'}",
            "Skills to study: " + ", ".join(item.get("suggested_skills") or skills or ["Repository setup and contribution workflow"]),
            "Skill suggestions are estimates. Check the issue and repository for the actual requirements.",
            "Why it appeared: " + ("; ".join(reasons[:4]) if reasons else "General open-issue discovery"),
            "",
            "Issue description:",
            body or "[No issue description supplied by GitHub.]",
            "",
            "Suggested starting approach:",
            EmailNotifier._generate_approach(item),
        ])

    @staticmethod
    def notify_digest(issues: List[Dict[str, Any]], learning_mode: bool = False) -> bool:
        if not issues and not learning_mode:
            logger.info("No new opportunities; no email sent.")
            return True
        if not EmailNotifier.is_configured():
            logger.error("SMTP is not configured; digest was not sent.")
            return False

        host = os.getenv("SMTP_HOST", "").strip()
        sender = os.getenv("SMTP_USER", "").strip()
        recipient = os.getenv("SMTP_RECIPIENT", "").strip() or sender
        password = os.getenv("SMTP_PASSWORD", "")
        use_ssl = os.getenv("SMTP_USE_SSL", "false").lower() in ("1", "true", "yes")
        use_tls = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")

        if not use_ssl and not use_tls and os.getenv("SMTP_PORT") != "465":
            logger.error("SMTP requires TLS or SSL; digest was not sent.")
            return False

        msg = EmailMessage()
        msg["Subject"] = (f"OpenSource Navigator: {len(issues)} learning suggestions"
                          if learning_mode else f"OpenSource Navigator: {len(issues)} new opportunities")
        msg["From"] = sender
        msg["To"] = recipient
        sections = [
            "OPEN SOURCE NAVIGATOR — DAILY OPPORTUNITY DIGEST",
            (f"No new qualifying issues found. Learning suggestions: {len(issues)}. Some may have been sent before."
             if learning_mode else f"New opportunities in this report: {len(issues)}"),
            "",
            "Ranking is heuristic. Open each issue to verify it is still open, unclaimed, in scope, and suitable before starting.",
            "",
        ]
        sections.extend(
            EmailNotifier._format_issue(item, index)
            for index, item in enumerate(issues, start=1)
        )
        sections.extend([
            "",
            "Reminder: unfamiliar technologies are not an exclusion. Use the learning-skills clues as a starting point, not as a definitive requirements list.",
            "— OpenSource Navigator",
        ])
        msg.set_content("\n".join(sections))

        try:
            port = int(os.getenv("SMTP_PORT", "587"))
            context = ssl.create_default_context()
            if use_ssl or port == 465:
                with smtplib.SMTP_SSL(host, port, timeout=30, context=context) as server:
                    server.login(sender, password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=30) as server:
                    if use_tls:
                        server.starttls(context=context)
                    server.login(sender, password)
                    server.send_message(msg)
            logger.info("Daily digest sent to %s (%d issues).", recipient, len(issues))
            return True
        except (OSError, smtplib.SMTPException, ValueError):
            logger.exception("Daily digest email failed.")
            return False

    @staticmethod
    def notify_issue(issue_data: Dict[str, Any]) -> bool:
        """Backward-compatible single-issue notification."""
        return EmailNotifier.notify_digest([issue_data])
