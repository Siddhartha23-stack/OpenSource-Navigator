"""Optional AI explainer interface.

No LLM provider is configured in this project version. This module deliberately
does not pretend to generate AI output. Daily discovery works without it.
"""


class AIExplainer:
    def __init__(self, api_key=None, model=None):
        self.api_key = api_key
        self.model = model

    def is_available(self) -> bool:
        return False

    def explain_issue(self, issue_data):
        """Return None until a real, configured LLM provider is implemented."""
        return None
