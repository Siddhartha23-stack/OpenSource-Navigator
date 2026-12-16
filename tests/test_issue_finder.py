
"""Tests for OpenSource Navigator issue discovery and ranking."""

from modules.issue_finder import (
    SkillProfile,
    IssueMatch,
    parse_issue_query,
    estimate_difficulty,
    rank_issues,
    match_issue_to_skills,
    filter_issues_by_language,
    filter_issues_by_labels,
    detect_duplicates,
)


PROFILE = SkillProfile(
    languages=[
        "Python",
        "C",
        "JavaScript",
        "Verilog",
        "MATLAB",
        "Embedded C",
    ],
    preferred_areas=[
        "embedded systems",
        "FPGA",
        "RTL design",
        "VLSI",
        "PCB design",
        "signal processing",
        "automation",
        "hardware",
        "digital electronics",
    ],
)


def test_skill_profile_creation():
    profile = SkillProfile(
        languages=["python", "javascript"],
        experience_years=3,
    )
    assert profile.languages == ["python", "javascript"]
    assert profile.experience_years == 3


def test_skill_profile_default_preferred_areas():
    profile = SkillProfile(languages=["python"])
    assert profile.preferred_areas == []


def test_issue_match_creation():
    match = IssueMatch(
        issue={"title": "test"},
        match_score=5.0,
        matching_languages=["python"],
        missing_languages=[],
        difficulty=5.0,
        reasons=["test reason"],
    )
    assert match.match_score == 5.0
    assert "python" in match.matching_languages


def test_parse_issue_query_language():
    result = parse_issue_query(language="python")
    assert "python" in result


def test_parse_issue_query_labels():
    result = parse_issue_query(labels=["bug"])
    assert "bug" in result


def test_parse_issue_query_difficulty():
    result = parse_issue_query(difficulty="beginner")
    assert "good first issue" in result


def test_estimate_difficulty_with_good_first_issue():
    issue = {"labels": ["bug", "good first issue"]}
    score = estimate_difficulty(issue)
    assert 0 <= score <= 4


def test_estimate_difficulty_with_help_wanted():
    issue = {"labels": ["help wanted"]}
    score = estimate_difficulty(issue)
    assert 0 <= score <= 5


def test_filter_issues_by_language():
    issues = [
        {"title": "Python issue", "language": "python"},
        {"title": "JS issue", "language": "javascript"},
        {"title": "No language", "body": "test"},
    ]
    filtered = filter_issues_by_language(issues, "python")
    assert len(filtered) == 1
    assert filtered[0]["language"] == "python"


def test_filter_issues_by_language_title_match():
    issues = [
        {"title": "Python script", "language": None},
        {"title": "JS script", "language": None},
    ]
    filtered = filter_issues_by_language(issues, "python")
    assert len(filtered) == 1


def test_filter_issues_by_labels():
    issues = [
        {"labels": ["bug", "documentation"]},
        {"labels": ["enhancement"]},
        {"labels": []},
    ]
    filtered = filter_issues_by_labels(issues, ["bug"])
    assert len(filtered) == 1


def test_detect_duplicates():
    new_issues = [
        {"id": 1, "title": "Test issue"},
        {"id": 2, "title": "New issue"},
    ]
    existing_issues = [
        {"id": 1, "title": "Test issue"},
        {"id": 3, "title": "Another"},
    ]

    duplicates = detect_duplicates(new_issues, existing_issues)
    assert duplicates[0] is True
    assert duplicates[1] is False


# Ranking tests


def test_issue_match_has_three_ranking_dimensions():
    issue = {
        "title": "Implement Verilog FPGA module",
        "body": "Add and test a simple FPGA module.",
        "labels": ["good first issue"],
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert 0 <= match.technical_relevance <= 10
    assert 0 <= match.contribution_accessibility <= 10
    assert 0 <= match.career_relevance <= 10


def test_incidental_body_mention_does_not_create_domain_match():
    issue = {
        "title": "Fix documentation formatting",
        "body": (
            "The project uses Verilog, FPGA, VLSI and signal processing "
            "in some examples."
        ),
        "labels": ["documentation"],
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert match.matching_languages == []
    assert match.technical_relevance == 0


def test_actionable_body_mention_can_create_domain_match():
    issue = {
        "title": "Improve hardware module",
        "body": "Implement and test a Verilog module for the project.",
        "labels": [],
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert "Verilog" in match.matching_languages
    assert match.technical_relevance > 0


def test_pcb_issue_has_high_career_relevance():
    issue = {
        "title": "Improve PCB layout in KiCad",
        "body": "Fix the existing board layout.",
        "labels": [],
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert match.career_relevance >= 9


def test_good_first_issue_is_classified_beginner():
    issue = {
        "title": "Add basic Verilog examples",
        "body": "Add a simple example and test it.",
        "labels": ["good first issue"],
    }

    matches = rank_issues([issue], PROFILE)

    assert matches[0].level == "beginner"


def test_overall_score_is_weighted_correctly():
    issue = {
        "title": "Design an FPGA module",
        "body": "Implement and test the FPGA module.",
        "labels": [],
    }

    match = match_issue_to_skills(issue, PROFILE)

    expected = round(
        match.technical_relevance * 0.25
        + match.career_relevance * 0.15
        + match.contribution_accessibility * 0.30
        + match.issue_quality * 0.30,
        2,
    )

    assert match.match_score == expected


def test_rank_issues_returns_highest_score_first():
    issues = [
        {
            "title": "Fix general documentation",
            "body": "Correct formatting.",
            "labels": ["documentation"],
        },
        {
            "title": "Implement FPGA design",
            "body": "Implement and test FPGA logic.",
            "labels": ["good first issue"],
        },
    ]

    matches = rank_issues(issues, PROFILE)

    assert matches[0].match_score >= matches[1].match_score


def test_no_skill_match_has_low_technical_relevance():
    issue = {
        "title": "Update website colors",
        "body": "Change the page background and typography.",
        "labels": [],
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert match.technical_relevance == 0


def test_default_query_is_not_limited_to_a_programming_language():
    query = parse_issue_query()

    assert "is:open" in query
    assert "language:" not in query


def test_unfamiliar_domain_issues_remain_rankable():
    issue = {
        "title": "Improve satellite image compression pipeline",
        "body": (
            "Implement a more efficient compression pipeline and add "
            "regression tests. " * 4
        ),
        "labels": ["help wanted"],
        "html_url": "https://github.com/example/project/issues/42",
        "repository_url": "https://api.github.com/repos/example/project",
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert match.technical_relevance == 0
    assert match.match_score > 0
    assert match.issue_quality > 0


def test_potential_new_technology_is_reported_as_a_clue():
    issue = {
        "title": "Implement Kubernetes deployment support",
        "body": "Add deployment manifests and test the configuration.",
        "labels": [],
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert "Kubernetes" in match.learning_skills


# Regression tests for corrected career relevance scoring


def test_unmatched_interests_receive_zero_career_relevance():
    issue = {
        "title": "Improve Kubernetes deployment configuration",
        "body": "Add support for deployment configuration and testing.",
        "labels": [],
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert match.career_relevance == 0.0
    assert match.match_score > 0.0


def test_matching_interest_retains_high_career_relevance():
    issue = {
        "title": "Improve PCB layout in KiCad",
        "body": "Fix the existing board layout.",
        "labels": [],
    }

    match = match_issue_to_skills(issue, PROFILE)

    assert match.career_relevance == 9.0
