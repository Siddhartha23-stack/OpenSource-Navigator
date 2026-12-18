
"""Domain-independent GitHub issue discovery and explainable ranking.

Scores are heuristic prioritization signals, not guarantees of issue quality,
difficulty, maintainer responsiveness, or successful contribution.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional

from config import DEFAULT_PER_PAGE, DIFFICULTY_LABEL_WEIGHTS


@dataclass
class SkillProfile:
    """Skills and optional interests; neither is a search restriction."""
    languages: List[str]
    experience_years: float = 0.0
    preferred_areas: List[str] = field(default_factory=list)
    learning_interests: List[str] = field(default_factory=list)


@dataclass
class IssueMatch:
    """Ranked issue plus transparent scoring evidence."""
    issue: Any
    match_score: float
    matching_languages: List[str]
    missing_languages: List[str]
    difficulty: Optional[float]
    reasons: List[str]
    technical_relevance: float = 0.0
    contribution_accessibility: float = 0.0
    career_relevance: float = 0.0
    level: str = "unclassified"
    learning_skills: List[str] = field(default_factory=list)
    issue_quality: float = 0.0


DOMAIN_KEYWORDS = {
    "fpga": ["fpga", "field programmable gate array", "bitstream"],
    "rtl design": ["rtl", "register transfer level", "verilog",
                   "systemverilog", "vhdl"],
    "vlsi": ["vlsi", "asic", "physical design", "chip design",
             "semiconductor", "place and route", "static timing analysis",
             "clock tree synthesis"],
    "embedded systems": ["embedded systems", "embedded firmware",
                         "microcontroller", "microcontrollers", "firmware",
                         "esp32", "arduino", "stm32", "8051"],
    "pcb design": ["pcb design", "printed circuit board", "schematic",
                   "altium", "kicad", "pcb layout", "circuit board"],
    "signal processing": ["signal processing", "digital signal processing",
                          "dsp", "fft", "dft", "filter design",
                          "image processing", "convolution"],
    "automation": ["automation", "github actions",
                   "continuous integration", "ci/cd",
                   "workflow automation"],
    "hardware": ["hardware", "digital electronics", "analog electronics",
                 "circuit design", "hardware debugging"],
    "digital electronics": ["digital electronics", "logic gates",
                            "digital logic", "combinational logic",
                            "sequential logic"],
}

ACTION_WORDS = (
    "implement", "add", "fix", "create", "develop", "update", "integrate",
    "optimize", "debug", "test", "port", "refactor", "design", "build",
    "support", "document", "replace", "improve", "configure", "migrate",
    "remove", "resolve", "introduce", "write", "extend", "upgrade",
)

TECHNOLOGY_TERMS = [
    "Python", "JavaScript", "TypeScript", "Java", "C", "C++", "C#",
    "Go", "Rust", "Ruby", "PHP", "Swift", "Kotlin", "Scala", "Julia",
    "SQL", "Bash", "Shell", "PowerShell", "Dart", "Elixir", "Haskell",
    "Lua", "Verilog", "SystemVerilog", "VHDL", "MATLAB", "Solidity",
    "HTML", "CSS", "React", "Node.js", "Django", "Flask", "FastAPI",
    "PyTorch", "TensorFlow", "OpenCV", "Docker", "Kubernetes", "Linux",
    "AWS", "Azure", "PostgreSQL", "Redis", "MongoDB", "ROS",
    "Terraform", "Git",
]

BEGINNER_LABELS = {"good first issue", "beginner", "easy"}
ADVANCED_LABELS = {
    "complex", "advanced", "expert", "architecture", "performance"
}


def _label_names(issue: Dict[str, Any]) -> List[str]:
    labels = issue.get("labels") or []
    return [
        str(label.get("name", "") if isinstance(label, dict) else label)
        .strip().lower()
        for label in labels
    ]


def _contains_term(text: str, term: str) -> bool:
    if not text or not term:
        return False

    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(term.lower())
        + r"(?![a-z0-9])"
    )
    return re.search(pattern, text.lower()) is not None


def _actionable_body_match(body: str, term: str) -> bool:
    for sentence in re.split(r"[\n.!?;]+", (body or "").lower()):
        if _contains_term(sentence, term) and any(
            _contains_term(sentence, action) for action in ACTION_WORDS
        ):
            return True

    return False


def _get_domain_keywords(area: str) -> List[str]:
    return DOMAIN_KEYWORDS.get(
        area.lower().strip(),
        [area.lower().strip()]
    )


def parse_issue_query(
    language: Optional[str] = None,
    labels: Optional[List[str]] = None,
    difficulty: Optional[str] = None,
) -> str:
    """Build a GitHub query. No language means all domains."""

    parts = ["is:issue", "is:open", "archived:false"]

    if language and language.strip():
        parts.append(f"language:{language.strip()}")

    for label in labels or []:
        clean = str(label).strip().replace('"', '\\"')
        if clean:
            parts.append(f'label:"{clean}"')

    difficulty_map = {
        "beginner": "good first issue",
        "easy": "good first issue",
        "intermediate": "help wanted",
        "medium": "help wanted",
        "advanced": "complex",
        "hard": "complex",
    }

    if difficulty:
        label = difficulty_map.get(difficulty.strip().lower())
        if label:
            parts.append(f'label:"{label}"')

    return " ".join(parts)


def search_issues(
    client: Any,
    language: Optional[str] = None,
    labels: Optional[List[str]] = None,
    difficulty: Optional[str] = None,
    page: int = 1,
    per_page: int = DEFAULT_PER_PAGE,
) -> Dict[str, Any]:

    query = parse_issue_query(language, labels, difficulty)

    return client.search_issues(
        query=query,
        page=max(1, page),
        per_page=max(1, min(per_page, 100))
    )


def _technical_score(issue: Dict[str, Any], profile: SkillProfile):

    title = str(issue.get("title") or "")
    body = str(issue.get("body") or "")
    label_text = " ".join(_label_names(issue))

    matching_languages = []
    matched_areas = []
    reasons = []
    score = 0.0

    for language in profile.languages:
        term = str(language).strip()

        if not term:
            continue

        if (
            _contains_term(title, term)
            or _contains_term(label_text, term)
        ):
            matching_languages.append(term)
            score += 2.5
            reasons.append(
                f"Existing skill appears in issue title/labels: {term}"
            )

        elif _actionable_body_match(body, term):
            matching_languages.append(term)
            score += 1.0
            reasons.append(
                f"Existing skill appears in an actionable task sentence: {term}"
            )

    for area in (
        list(profile.preferred_areas)
        + list(profile.learning_interests)
    ):
        area = str(area).strip()

        if not area:
            continue

        terms = _get_domain_keywords(area)

        title_hits = [
            term for term in terms
            if _contains_term(title, term)
            or _contains_term(label_text, term)
        ]

        body_hits = [
            term for term in terms
            if _actionable_body_match(body, term)
        ]

        if title_hits:
            matched_areas.append(area)
            score += 2.5
            reasons.append(
                f"Declared interest appears in issue title/labels: {area}"
            )

        elif body_hits:
            matched_areas.append(area)
            score += 1.25
            reasons.append(
                f"Declared interest appears in an actionable task sentence: {area}"
            )

    return min(10.0, score), matching_languages, matched_areas, reasons


def _interest_score(
    matched_areas: List[str],
    profile: SkillProfile
) -> float:
    """Score interest alignment without rewarding unrelated issues."""

    if not matched_areas:
        return 0.0

    unique_areas = {
        area.strip().lower()
        for area in matched_areas
        if area.strip()
    }

    if not unique_areas:
        return 0.0

    return min(
        10.0,
        9.0 + 0.5 * (len(unique_areas) - 1)
    )


def _accessibility_score(issue: Dict[str, Any]) -> float:

    labels = set(_label_names(issue))
    score = 5.0

    if labels & BEGINNER_LABELS:
        score += 3.0

    if "help wanted" in labels:
        score += 1.0

    if "documentation" in labels:
        score += 0.75

    if labels & ADVANCED_LABELS:
        score -= 2.5

    body = str(issue.get("body") or "")

    if len(body.strip()) < 80:
        score -= 1.0

    elif 150 <= len(body) <= 2500:
        score += 0.5

    if len(body) > 5000:
        score -= 1.0

    return round(max(0.0, min(10.0, score)), 2)


def _quality_score(issue: Dict[str, Any]) -> float:

    title = str(issue.get("title") or "").strip()
    body = str(issue.get("body") or "").strip()
    labels = _label_names(issue)

    score = 4.0

    if len(title) >= 12:
        score += 1.0

    if len(body) >= 150:
        score += 1.5

    if len(body) >= 500:
        score += 0.5

    if labels:
        score += 0.5

    if issue.get("html_url"):
        score += 0.5

    if issue.get("repository_url"):
        score += 0.5

    if issue.get("comments", 0):
        score += 0.5

    return round(min(10.0, score), 2)


def _extract_learning_skills(
    issue: Dict[str, Any],
    known: List[str]
) -> List[str]:

    text = " ".join([
        str(issue.get("title") or ""),
        str(issue.get("body") or ""),
        " ".join(_label_names(issue)),
    ])

    known_lower = {str(x).lower() for x in known}
    found = []

    for term in TECHNOLOGY_TERMS:
        if (
            term.lower() not in known_lower
            and _contains_term(text, term)
        ):
            found.append(term)

    return found[:8]


def suggested_skills(issue: Dict[str, Any]) -> List[str]:
    """Suggest study topics from repository language and explicit issue text."""
    text = " ".join([
        str(issue.get("title") or ""), str(issue.get("body") or ""),
        " ".join(_label_names(issue)),
    ])
    topics = []
    language = issue.get("repository_language")
    if language:
        topics.append(str(language))
    topics.extend(term for term in TECHNOLOGY_TERMS if _contains_term(text, term))
    topics.extend(area for area, terms in DOMAIN_KEYWORDS.items()
                  if any(_contains_term(text, term) for term in terms))
    if any(_contains_term(text, term) for term in ("test", "tests", "testing")):
        topics.append("Automated testing")
    if any(_contains_term(text, term) for term in ("documentation", "docs", "readme")):
        topics.append("Technical documentation")
    unique = []
    for topic in topics:
        if topic.lower() not in {value.lower() for value in unique}:
            unique.append(topic)
    return unique[:8] or ["Repository setup and contribution workflow"]


def _classify_level(
    issue: Dict[str, Any],
    difficulty: float,
    accessibility: float
) -> str:

    labels = set(_label_names(issue))

    if labels & BEGINNER_LABELS:
        return "beginner"

    if "help wanted" in labels:
        return "intermediate"

    if labels & ADVANCED_LABELS or difficulty >= 8:
        return "advanced"

    if accessibility >= 7 and difficulty <= 6:
        return "beginner"

    return "intermediate" if difficulty <= 7 else "advanced"


def match_issue_to_skills(
    issue: Dict[str, Any],
    skill_profile: SkillProfile
) -> IssueMatch:

    technical, matching, areas, reasons = _technical_score(
        issue,
        skill_profile
    )

    accessibility = _accessibility_score(issue)
    interest = _interest_score(areas, skill_profile)
    quality = _quality_score(issue)

    # Existing skills improve ranking, but never exclude unfamiliar domains.
    overall = round(
        technical * 0.25
        + interest * 0.15
        + accessibility * 0.30
        + quality * 0.30,
        2
    )

    labels = _label_names(issue)

    known = {
        str(x).strip().lower()
        for x in skill_profile.languages
    }

    missing = sorted({
        label.split(":", 1)[1].strip()
        for label in labels
        if label.startswith("language:")
        and label.split(":", 1)[1].strip().lower() not in known
    })

    learning = _extract_learning_skills(
        issue,
        skill_profile.languages
    )

    if not matching and not areas:
        reasons.append(
            "No direct match to listed skills/interests; retained for exploration."
        )

    reasons.extend([
        f"Technical relevance (existing skills/interests): {technical}/10",
        f"Interest alignment: {interest}/10",
        f"Contribution accessibility: {accessibility}/10 (heuristic)",
        f"Issue information quality: {quality}/10 (heuristic)",
    ])

    if learning:
        reasons.append(
            "Potential technologies to investigate: "
            + ", ".join(learning)
        )

    return IssueMatch(
        issue=issue,
        match_score=overall,
        matching_languages=matching,
        missing_languages=missing,
        difficulty=None,
        reasons=reasons,
        technical_relevance=round(technical, 2),
        contribution_accessibility=accessibility,
        career_relevance=interest,
        learning_skills=learning,
        issue_quality=quality,
    )


def estimate_difficulty(issue: Dict[str, Any]) -> float:

    labels = _label_names(issue)
    score = 5.0

    for label, weight in DIFFICULTY_LABEL_WEIGHTS.items():
        if label in labels:
            score += weight

    body = str(issue.get("body") or "")

    if len(body) > 2000:
        score += 1

    if len(body) > 5000:
        score += 1

    if len(str(issue.get("title") or "")) > 100:
        score += 1

    return round(max(0.0, min(10.0, score)), 1)


def rank_issues(
    issues: List[Dict[str, Any]],
    skill_profile: SkillProfile
) -> List[IssueMatch]:

    matches = []

    for issue in issues:
        match = match_issue_to_skills(issue, skill_profile)

        match.difficulty = estimate_difficulty(issue)

        match.level = _classify_level(
            issue,
            match.difficulty,
            match.contribution_accessibility
        )

        match.reasons.extend([
            f"Estimated difficulty: {match.difficulty}/10 (heuristic)",
            f"Contribution level: {match.level} (heuristic)",
        ])

        matches.append(match)

    return sorted(
        matches,
        key=lambda x: (
            -x.match_score,
            -x.technical_relevance,
            x.difficulty if x.difficulty is not None else 5
        )
    )


def filter_issues_by_language(
    issues: List[Dict[str, Any]],
    language: str
) -> List[Dict[str, Any]]:

    target = language.strip().lower()

    return [
        issue for issue in issues
        if str(issue.get("language") or "").lower() == target
        or _contains_term(str(issue.get("title") or ""), target)
    ]


def filter_issues_by_labels(
    issues: List[Dict[str, Any]],
    labels: List[str]
) -> List[Dict[str, Any]]:

    targets = {
        str(x).strip().lower()
        for x in labels
        if str(x).strip()
    }

    return [
        issue for issue in issues
        if targets.intersection(_label_names(issue))
    ]


def detect_duplicates(
    new_issues: List[Dict[str, Any]],
    existing_issues: List[Dict[str, Any]]
) -> List[bool]:

    ids = {
        x.get("id")
        for x in existing_issues
        if x.get("id") is not None
    }

    titles = {
        re.sub(
            r"\s+",
            " ",
            str(x.get("title") or "").strip()
        ).casefold()
        for x in existing_issues
        if x.get("title")
    }

    return [
        (
            x.get("id") is not None
            and x.get("id") in ids
        )
        or (
            bool(str(x.get("title") or "").strip())
            and re.sub(
                r"\s+",
                " ",
                str(x.get("title") or "").strip()
            ).casefold() in titles
        )
        for x in new_issues
    ]
