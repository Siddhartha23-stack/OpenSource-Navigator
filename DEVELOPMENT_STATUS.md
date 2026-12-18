# Development status

## Current implementation

GitHub Actions schedules the daily digest at 03:30 UTC and a backup at 05:00 UTC. The workflow checks out development and saves notification history on navigator-state. See README.md for setup and limitations.

The application verifies issue and repository state, ranks issues, and sends a digest. When no new issues qualify it sends learning suggestions or a status message if no verified suggestions are available.

## Verification

Run the test suite from the project directory

~~~powershell
.\.venv\Scripts\python.exe -m pytest tests -v
~~~

The latest local run passed 73 tests. The SMTP test workflow completed successfully and the recipient confirmed receipt. Check the Daily contribution digest workflow in GitHub Actions for current hosted run results.

The system cannot guarantee delivery if GitHub, the network or SMTP fails. A failure between email delivery and saving history can cause a repeated suggestion.
