from automation.daily_search import SEARCH_QUERIES, collect_issues
from automation.user_profile import MY_SKILLS


def test_search_queries_cover_all_domains_without_language_filter():
    assert any(query == "is:issue is:open" for query in SEARCH_QUERIES)
    assert all("language:" not in query for query in SEARCH_QUERIES)


def test_collect_issues_deduplicates_and_keeps_unfamiliar_domains():
    item = {
        "id": 998877,
        "title": "Improve satellite image compression pipeline",
        "body": "Implement a more efficient compression pipeline and add regression tests. " * 4,
        "labels": [{"name": "help wanted"}],
        "html_url": "https://github.com/example/satellite/issues/1",
        "repository_url": "https://api.github.com/repos/example/satellite",
        "comments": 2,
    }

    class FakeClient:
        def __init__(self):
            self.calls = 0

        def search_issues(self, **kwargs):
            self.calls += 1
            return {"total_count": 1, "items": [item]}

    client = FakeClient()
    results = collect_issues(client)
    assert client.calls == len(SEARCH_QUERIES)
    assert len(results) == 1
    assert results[0].technical_relevance == 0
    assert results[0].match_score > 0
