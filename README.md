# OpenSource Navigator

OpenSource Navigator discovers open GitHub issues across **all domains and repository languages**. Your current skills and interests improve ranking, but they are not search filters: unfamiliar projects remain eligible so you can learn what is needed.

## What it does

- Searches open issues in multiple categories (good first issue, help wanted, bug, enhancement, documentation, and a broad open-issue search).
- Deduplicates overlapping search results.
- Verifies shortlisted repositories and live issue state through GitHub before displaying or emailing recommendations. Invalid URLs, pull requests, closed issues, missing resources, and archived repositories are skipped.
- Ranks issues using existing-skill relevance, interest alignment, contribution accessibility, and issue-description quality.
- Identifies possible technologies mentioned in issue text. These are clues to investigate, not guaranteed requirements.
- Produces a cautious suggested starting approach.
- Can send one daily digest email instead of one email per issue.
- Tracks issues included in a successfully sent digest in SQLite so they are not emailed again.
- Defaults to dry-run mode. It never sends email or changes the database unless `--send-email` is supplied.

All scores and difficulty levels are heuristics. Always open the issue and confirm that it remains open, is not already claimed, and is within the maintainer's intended scope.

## Setup (Windows CMD)

```cmd
cd /d "C:\Users\Admin\Desktop\OpenSource_Navigator_optimized"
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and add a GitHub token if available. Configure SMTP only when ready to receive email. Never share or commit `.env`.

## Run a safe search

```cmd
py -m py_compile config.py modules\github_api.py modules\issue_finder.py modules\email_notifier.py automation\daily_search.py database\db.py database\models.py
py -m pytest tests -v
py -m automation.daily_search
```

The default run is DRY RUN: no email is sent and no contribution rows are written.

GitHub authentication is optional. A rejected token triggers a retry without authentication for public resources. Rate limits and service failures can interrupt verification. In that case the run stops without sending a digest. Live verification adds API requests and may take several minutes with the default request delay.

## Send one digest

After configuring SMTP and verifying the settings with your email provider:

```cmd
py -m automation.daily_search --send-email
```

This sends one digest to `SMTP_RECIPIENT` (or `SMTP_USER` if no recipient is supplied). Only issues in a successfully sent digest are recorded as discovered.

## Daily schedule (Windows Task Scheduler)

After a manual `--send-email` run succeeds, create a daily task:
1. Open **Task Scheduler** and choose **Create Basic Task**.
2. Name it `OpenSource Navigator Daily`.
3. Trigger: **Daily**, start time **9:00 AM**.
4. Action: **Start a program**.
5. Program: `C:\Windows\System32\cmd.exe`
6. Arguments: `/c ""C:\Users\Admin\Desktop\OpenSource_Navigator_optimized\run_daily_digest.bat""`
7. Start in: `C:\Users\Admin\Desktop\OpenSource_Navigator_optimized`

Confirm Windows uses India Standard Time. The batch file writes output to `logs\daily_search.log`. Keep the computer awake and connected to the internet; a local task cannot run while the computer is off or asleep.

## Ranking and limitations

- Search is not restricted by programming language or domain.
- Existing skills/interests are ranking signals only.
- The technology list is a limited vocabulary. It may miss unfamiliar tools or incorrectly identify incidental mentions.
- No automated ranking can confirm that maintainers will accept a contribution.
- The suggested approach is a starting checklist, not a repository-inspected implementation plan.
- This version does not call an LLM or automatically clone repositories. It does not invent file paths or claim to have run project tests.
