# OpenSource Navigator

OpenSource Navigator finds open GitHub issues, ranks them against your skills and interests, and emails a daily digest. GitHub Actions runs the job in the cloud, even when your laptop is off.

## Daily email

The primary run starts at 9:00 AM IST (03:30 UTC). A backup runs at 10:30 AM IST (05:00 UTC) if no successful run was recorded that UTC day. GitHub may delay or miss scheduled runs.

The digest includes up to 15 new qualifying issues by default. Each entry includes the issue and repository links, description, estimated difficulty, ranking reasons, skills to investigate, and a suggested starting approach.

When no new issues qualify, the email includes up to five verified learning suggestions. These can include lower-scoring or previously emailed issues. The email labels these suggestions. If no open issues can be verified, the email reports that no suggestions are available. API or SMTP failures can prevent delivery.

Skills and difficulty are estimates based on available text and repository metadata. Check the repository and maintainer comments before starting work.

## GitHub Actions setup

The workflow is in .github/workflows/daily-digest.yml on main. It checks out application code from development. Notification IDs and the last successful run date are saved to navigator-state. The workflow needs permission to write repository contents.

Configure repository Actions secrets under Settings > Secrets and variables > Actions.

| Secret | Value |
| --- | --- |
| SMTP_HOST | Your mail provider's SMTP host |
| SMTP_PORT | Usually 587 for STARTTLS or 465 for SSL |
| SMTP_USER | SMTP login and sender address |
| SMTP_PASSWORD | SMTP password or provider-issued app password |
| SMTP_RECIPIENT | Recipient email address |

Keep credentials in GitHub secrets or your private local .env file. Never commit them. The SMTP test email workflow can be run manually under Actions.

Open Actions > Daily contribution digest > Run workflow for a manual run. Leave send_email unchecked for a dry run. Check it to send a digest and save notification history.

Scheduled workflows run on the default branch. GitHub may disable schedules in public repositories after 60 days without repository activity. Check the Actions page if mail stops. The backup uses the same GitHub scheduler and cannot run if the workflow is disabled. GitHub may also delay or drop runs under heavy load.

## How recommendations work

Search covers multiple issue labels and a broad open-issue query across languages. The application deduplicates search results, ranks candidates, and checks repository identity and live issue state. It skips pull requests, archived repositories, invalid links and closed or missing issues.

The profile in automation/user_profile.py controls skill and interest ranking. Edit it to reflect your skills and learning interests. Unfamiliar technologies remain eligible.

Successful email delivery is followed by saving notified IDs. The history branch stores IDs and a run date. A failure after sending but before saving history can cause a repeat. Learning suggestions may intentionally repeat.

## Local development

From the repository directory in PowerShell

~~~powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m pytest tests -v
.\.venv\Scripts\python.exe -m automation.daily_search
~~~

Copy the example only if you do not already have a .env file. GitHub authentication is optional. Set GITHUB_TOKEN in your private .env file if needed. The default command is a dry run.

To send a local digest after configuring SMTP

~~~powershell
.\.venv\Scripts\python.exe -m automation.daily_search --send-email
~~~

Local email runs use SQLite unless NAVIGATOR_SEEN_FILE is set. Local history is separate from the GitHub Actions history. The Windows batch file is an optional local runner. Daily cloud scheduling does not require it.

## Limitations

The tool uses heuristic ranking and a limited technology vocabulary. It cannot guarantee that an issue is unclaimed or that maintainers will accept a contribution. The suggested approach is a starting checklist. The tool does not clone repositories or submit pull requests.
