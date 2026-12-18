"""GitHub REST API client with serial requests and bounded backoff."""
import time
import re
from urllib.parse import urlsplit
from typing import Any, Dict, List, Optional, Tuple

import requests

from config import (
    GITHUB_API_BASE, GITHUB_TIMEOUT, GITHUB_TOKEN,
    GITHUB_REQUEST_DELAY_SECONDS,
)


class GitHubAPIError(RuntimeError):
    """Raised for GitHub API failures that the caller cannot recover from."""


class GitHubNotFoundError(GitHubAPIError):
    """The requested resource is unavailable or does not exist."""


class GitHubAPIClient:
    MAX_RATE_LIMIT_RETRIES = 3
    MAX_SERVER_RETRIES = 2
    SECONDARY_LIMIT_BASE_WAIT = 60

    def __init__(self, token: Optional[str] = None):
        self.token = token or GITHUB_TOKEN
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "OpenSource-Navigator",
        })
        if self.token:
            # Retain the original project header format for compatibility.
            self.session.headers.update({"Authorization": f"token {self.token}"})
        self.rate_limit_remaining: Optional[int] = None
        self.rate_limit_reset: Optional[int] = None
        self._last_request_at: Optional[float] = None

    def close(self) -> None:
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def parse_issue_query(
        self, language: Optional[str] = None,
        labels: Optional[List[str]] = None,
        difficulty: Optional[str] = None,
    ) -> str:
        from modules.issue_finder import parse_issue_query
        return parse_issue_query(language, labels, difficulty)

    def _pace_request(self) -> None:
        if self._last_request_at is not None and GITHUB_REQUEST_DELAY_SECONDS > 0:
            elapsed = time.monotonic() - self._last_request_at
            wait = GITHUB_REQUEST_DELAY_SECONDS - elapsed
            if wait > 0:
                time.sleep(wait)
        self._last_request_at = time.monotonic()

    def _handle_rate_limit(self, response: requests.Response) -> None:
        try:
            value = response.headers.get("X-RateLimit-Remaining")
            self.rate_limit_remaining = int(value) if value is not None else None
        except (TypeError, ValueError):
            self.rate_limit_remaining = None
        try:
            value = response.headers.get("X-RateLimit-Reset")
            self.rate_limit_reset = int(value) if value is not None else None
        except (TypeError, ValueError):
            self.rate_limit_reset = None

    def _check_rate_limit(self) -> None:
        if self.rate_limit_remaining == 0:
            if self.rate_limit_reset is None:
                raise GitHubAPIError(
                    "GitHub primary rate limit is exhausted and no reset "
                    "timestamp was returned. Try again later."
                )
            wait = max(0, self.rate_limit_reset - int(time.time()) + 1)
            if wait:
                print(f"Primary GitHub rate limit exhausted; waiting {wait}s.")
                time.sleep(wait)

    @staticmethod
    def _response_message(response: requests.Response) -> str:
        try:
            data = response.json()
            if isinstance(data, dict):
                return str(data.get("message") or response.text)
        except ValueError:
            pass
        return response.text or ""

    def _is_rate_limit_error(self, response: requests.Response) -> bool:
        if response.status_code == 429:
            return True
        if response.status_code != 403:
            return False
        message = self._response_message(response).lower()
        return (
            "rate limit" in message
            or "secondary rate limit" in message
            or response.headers.get("Retry-After") is not None
        )

    def _rate_limit_wait(
        self, response: requests.Response, retry_number: int
    ) -> Tuple[int, str]:
        retry_after = response.headers.get("Retry-After")
        if retry_after:
            try:
                return max(1, int(float(retry_after))), "Retry-After"
            except (TypeError, ValueError):
                pass

        remaining = response.headers.get("X-RateLimit-Remaining")
        if remaining == "0":
            reset = response.headers.get("X-RateLimit-Reset")
            try:
                return max(1, int(reset) - int(time.time()) + 1), "primary reset"
            except (TypeError, ValueError):
                raise GitHubAPIError(
                    "Primary rate limit exhausted, but reset time is unavailable."
                )
        return (
            self.SECONDARY_LIMIT_BASE_WAIT * (2 ** retry_number),
            "secondary rate-limit backoff",
        )

    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        self._check_rate_limit()
        rate_retries = 0
        server_retries = 0
        auth_fallback = False

        while True:
            self._pace_request()
            try:
                response = self.session.request(
                    method, url, timeout=GITHUB_TIMEOUT, **kwargs
                )
            except requests.Timeout as exc:
                raise GitHubAPIError(
                    f"GitHub request timed out after {GITHUB_TIMEOUT}s."
                ) from exc
            except requests.ConnectionError as exc:
                raise GitHubAPIError(
                    "Could not connect to GitHub. Check your internet connection."
                ) from exc
            except requests.RequestException as exc:
                raise GitHubAPIError(f"GitHub request failed: {exc}") from exc

            self._handle_rate_limit(response)

            if response.status_code == 401 and self.token and not auth_fallback:
                # Public discovery can continue if the configured token is invalid.
                self.session.headers.pop("Authorization", None)
                self.token = None
                auth_fallback = True
                print("GitHub rejected the token; retrying without authentication.")
                continue

            if self._is_rate_limit_error(response):
                if rate_retries >= self.MAX_RATE_LIMIT_RETRIES:
                    raise GitHubAPIError(
                        "GitHub rate limit remains active after bounded retries. "
                        "Stop requests and try again later. "
                        f"GitHub response: {self._response_message(response)}"
                    )
                wait, reason = self._rate_limit_wait(response, rate_retries)
                rate_retries += 1
                print(
                    f"GitHub {reason}; waiting {wait}s "
                    f"(retry {rate_retries}/{self.MAX_RATE_LIMIT_RETRIES})."
                )
                time.sleep(wait)
                continue

            if response.status_code in (500, 502, 503, 504):
                if server_retries >= self.MAX_SERVER_RETRIES:
                    raise GitHubAPIError(
                        f"GitHub server error {response.status_code}: "
                        f"{self._response_message(response)}"
                    )
                wait = 2 ** (server_retries + 1)
                server_retries += 1
                print(f"GitHub server returned {response.status_code}; retrying in {wait}s.")
                time.sleep(wait)
                continue

            if response.status_code >= 400:
                error = GitHubNotFoundError if response.status_code == 404 else GitHubAPIError
                raise error(
                    f"GitHub API error {response.status_code}: "
                    f"{self._response_message(response)}"
                )
            return response

    def search_issues(
        self, query: str, page: int = 1, per_page: int = 30,
        sort: Optional[str] = "updated", order: str = "desc",
    ) -> Dict[str, Any]:
        params = {
            "q": query, "page": max(1, int(page)),
            "per_page": max(1, min(int(per_page), 100)),
        }
        if sort:
            params["sort"] = sort
            params["order"] = order if order in ("asc", "desc") else "desc"
        response = self._request(
            "GET", f"{GITHUB_API_BASE}/search/issues", params=params
        )
        try:
            data = response.json()
        except ValueError as exc:
            raise GitHubAPIError("GitHub returned invalid JSON for issue search.") from exc
        return {
            "total_count": data.get("total_count", 0),
            "items": data.get("items", []),
            "page": params["page"], "per_page": params["per_page"],
        }

    def get_issue(self, owner: str, repo: str, issue_number: int) -> Dict[str, Any]:
        response = self._request(
            "GET", f"{GITHUB_API_BASE}/repos/{owner}/{repo}/issues/{issue_number}"
        )
        return response.json()

    def get_repo(self, owner: str, repo: str) -> Dict[str, Any]:
        response = self._request(
            "GET", f"{GITHUB_API_BASE}/repos/{owner}/{repo}"
        )
        return response.json()

    def verify_issue(self, issue: Dict[str, Any], repositories=None):
        """Return a live open issue, or None for invalid/unavailable resources.

        repositories is a per-run cache keyed by lowercase owner and name.
        Transport and rate-limit failures propagate to the caller.
        """
        if not isinstance(issue, dict) or "pull_request" in issue:
            return None
        url = issue.get("html_url")
        if not isinstance(url, str):
            return None
        try:
            parsed = urlsplit(url)
        except ValueError:
            return None
        if (parsed.scheme != "https" or parsed.netloc.lower() != "github.com"
                or parsed.query or parsed.fragment):
            return None
        match = re.fullmatch(
            r"/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)/issues/([1-9][0-9]*)/?",
            parsed.path,
        )
        if not match:
            return None
        owner, repo, number = match.groups()
        if repo in (".", "..") or issue.get("number") != int(number):
            return None
        repository_url = issue.get("repository_url")
        if repository_url is not None and (
            not isinstance(repository_url, str)
            or repository_url.rstrip("/").lower()
            != f"{GITHUB_API_BASE}/repos/{owner}/{repo}".lower()
        ):
            return None
        cache = repositories if repositories is not None else {}
        key = (owner.lower(), repo.lower())
        try:
            if key not in cache:
                try:
                    cache[key] = self.get_repo(owner, repo)
                except GitHubNotFoundError:
                    cache[key] = None
            metadata = cache[key]
            if (not isinstance(metadata, dict) or metadata.get("archived")
                    or str(metadata.get("full_name", "")).lower() != "/".join(key)):
                return None
            live = self.get_issue(owner, repo, int(number))
        except GitHubNotFoundError:
            return None
        if (not isinstance(live, dict) or live.get("id") != issue.get("id")
                or not isinstance(live.get("id"), int)
                or live.get("number") != int(number)
                or live.get("state") != "open" or "pull_request" in live
                or str(live.get("html_url", "")).rstrip("/").lower()
                != url.rstrip("/").lower()):
            return None
        return live
