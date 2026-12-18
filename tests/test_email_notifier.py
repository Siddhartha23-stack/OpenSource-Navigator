from modules.email_notifier import EmailNotifier


def test_bug_approach_mentions_reproduction_and_tests():
    issue = {
        "title": "Fix crash on startup",
        "labels": [{"name": "bug"}],
    }
    approach = EmailNotifier._generate_approach(issue)
    assert "Reproduce" in approach
    assert "regression test" in approach


def test_digest_issue_format_includes_both_github_links():
    item = {
        "title": "Add feature",
        "repository": "owner/repo",
        "repository_html_url": "https://github.com/owner/repo",
        "url": "https://github.com/owner/repo/issues/1",
        "labels": [],
        "reasons": [],
    }
    text = EmailNotifier._format_issue(item, 1)
    assert "https://github.com/owner/repo" in text
    assert "https://github.com/owner/repo/issues/1" in text



def test_digest_sends_one_message_for_multiple_issues(monkeypatch):
    import smtplib

    sent = []

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def starttls(self, **kwargs):
            pass
        def login(self, user, password):
            pass
        def send_message(self, message):
            sent.append(message)

    monkeypatch.setenv("SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "sender@example.test")
    monkeypatch.setenv("SMTP_PASSWORD", "test-only")
    monkeypatch.setenv("SMTP_USE_TLS", "true")
    monkeypatch.setenv("SMTP_USE_SSL", "false")
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    issues = [
        {"title": "Issue A", "url": "https://github.com/a/b/issues/1"},
        {"title": "Issue B", "url": "https://github.com/a/b/issues/2"},
    ]
    assert EmailNotifier.notify_digest(issues) is True
    assert len(sent) == 1
    body = sent[0].get_content()
    assert "Issue A" in body and "Issue B" in body


def test_empty_digest_does_not_send(monkeypatch):
    assert EmailNotifier.notify_digest([]) is True


def test_digest_requires_encrypted_transport(monkeypatch):
    import smtplib
    from unittest.mock import Mock

    for key, value in {
        "SMTP_HOST": "smtp.example.test", "SMTP_PORT": "587",
        "SMTP_USER": "sender@example.test", "SMTP_PASSWORD": "test-only",
        "SMTP_USE_SSL": "false", "SMTP_USE_TLS": "false",
    }.items():
        monkeypatch.setenv(key, value)
    smtp = Mock()
    monkeypatch.setattr(smtplib, "SMTP", smtp)
    assert EmailNotifier.notify_digest([{"title": "Example"}]) is False
    smtp.assert_not_called()


def test_digest_contains_real_line_breaks(monkeypatch):
    import smtplib
    from unittest.mock import MagicMock

    for key, value in {
        "SMTP_HOST": "smtp.example.test", "SMTP_PORT": "587",
        "SMTP_USER": "sender@example.test", "SMTP_PASSWORD": "test-only",
        "SMTP_USE_SSL": "false", "SMTP_USE_TLS": "true",
    }.items():
        monkeypatch.setenv(key, value)
    smtp = MagicMock()
    monkeypatch.setattr(smtplib, "SMTP", smtp)
    assert EmailNotifier.notify_digest([{"title": "Example"}])
    message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    assert "\nRepository:" in message.get_content()
