"""
Tests for the Brand Compliance Agent.
Verifies deterministic rules work offline (no API key required).
"""

import os
import sys
from pathlib import Path

# Allow `from core.compliance import ...` from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.compliance import audit_content  # noqa: E402

# Path to the shipped brand guidelines — same source as the app
GUIDELINES_PATH = Path(__file__).resolve().parent.parent / "data" / "brand_guidelines.json"
with open(GUIDELINES_PATH, encoding="utf-8") as f:
    BANNED_TERMS = [e["term"] for e in __import__("json").load(f).get("banned_terms", [])]


def test_clean_content_scores_high():
    """Well-written, compliant content should score near-perfect."""
    clean = (
        "# Digital Transformation Insights\n\n"
        "Our team used agile practices to deliver measurable results. "
        "Clients reported faster delivery times and improved satisfaction scores. "
        "Results may vary based on project scope."
    )
    report = audit_content(clean, "clean.md")
    assert report.score >= 80, f"Expected high score, got {report.score}: {[i.description for i in report.issues]}"


def test_banned_terms_detected():
    """All banned terms present in the test input must be flagged."""
    bad = "This is world-class, cutting-edge, leverage-based, " \
          "best-in-class, revolutionary, game-changer, seamless strategy."
    report = audit_content(bad, "bad.md")
    descriptions = " ".join(i.description for i in report.issues)
    # Only check terms that appear in our sample
    sample_terms = ["world-class", "cutting-edge", "leverage", "best-in-class",
                    "revolutionary", "game-changer", "seamless"]
    for term in sample_terms:
        assert term.lower() in descriptions.lower(), f"Banned term '{term}' not detected"


def test_unsourced_stat_flagged():
    """A percentage without a source citation should be flagged as a claim issue."""
    stat_content = "Our solution improves efficiency by 97 percent today."
    report = audit_content(stat_content, "stats.md")
    claim_issues = [i for i in report.issues if i.category == "claims"]
    assert claim_issues, "Expected a claims issue for unsourced statistic"


def test_unsourced_stat_with_source_is_okay():
    """A percentage with a source nearby should NOT be flagged."""
    sourced = ("According to our internal study, our solution improves efficiency by "
               "97 percent. Source: Q3 2025 Client Survey.")
    report = audit_content(sourced, "sourced.md")
    claim_issues = [i for i in report.issues if i.category == "claims"]
    assert not claim_issues, f"Expected no claims issue, got: {[i.description for i in claim_issues]}"


def test_readability_run_on_sentence_flagged():
    """Extremely long sentences should trigger readability flags."""
    runon = ("This is a very long sentence that goes on and on and on without ever " * 6 +
             "stopping, which hurts readability for busy marketing readers.")
    report = audit_content(runon, "runon.md")
    read_issues = [i for i in report.issues if i.category == "readability"]
    assert read_issues, "Expected readability issue for run-on sentence"


def test_score_decreases_with_more_issues():
    """More severe issues must produce a lower score."""
    few = audit_content("This is seamless stuff.", "few.md")
    many = audit_content("world-class cutting-edge synergy leverage best-in-class "
                         "revolutionary game-changer seamless 97 percent today.", "many.md")
    assert many.score < few.score, f"Expected many.score ({many.score}) < few.score ({few.score})"


def test_report_has_required_fields():
    """Every report must expose score, verdict, mode, issues, metrics."""
    report = audit_content("Hello world.", "hello.md")
    assert isinstance(report.score, int)
    assert report.score > 0
    assert report.verdict
    assert report.mode in ("rules", "rules+llm")
    assert isinstance(report.issues, list)
    assert isinstance(report.metrics, dict)


def test_run_online_when_api_key_missing():
    """Without an API key, mode should be 'rules' and LLM failure must not crash."""
    os.environ.pop("GEMINI_API_KEY", None)
    report = audit_content("Clean content here.", "hello.md")
    assert report.mode == "rules"
    assert report.score > 0
