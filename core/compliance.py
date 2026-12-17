"""
Brand Compliance Agent
======================
Scores marketing copy against brand guidelines using a hybrid approach:
  1. Deterministic rules (banned terms, readability, SEO limits)
  2. LLM analysis (tone, claims, inclusive language) when an API key is present

This dual-mode design means the tool is demo-able offline (rules only)
and production-grade online (rules + LLM).
"""

from __future__ import annotations

import json
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path

GUIDELINES_PATH = Path(__file__).parent.parent / "data" / "brand_guidelines.json"


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class Issue:
    """A single compliance issue found in the content."""
    category: str        # e.g. "terminology", "readability", "claims", "tone"
    severity: str        # "high" | "medium" | "low"
    description: str
    evidence: str        # the offending text
    suggestion: str
    line_hint: int = 0   # approximate line number (1-based)


@dataclass
class ComplianceReport:
    """Full audit result for one piece of content."""
    content_name: str
    score: int                            # 0-100
    issues: list[Issue] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    mode: str = "rules"                   # "rules" or "rules+llm"

    @property
    def verdict(self) -> str:
        if self.score >= 90:
            return "PASS — publish ready"
        if self.score >= 70:
            return "NEEDS REVIEW — minor fixes"
        if self.score >= 50:
            return "NEEDS WORK — several fixes"
        return "FAIL — major rework required"

    def to_dict(self) -> dict:
        return {
            "content_name": self.content_name,
            "score": self.score,
            "verdict": self.verdict,
            "mode": self.mode,
            "metrics": self.metrics,
            "issues": [vars(i) for i in self.issues],
        }


# ---------------------------------------------------------------------------
# Deterministic rule engine
# ---------------------------------------------------------------------------

def load_guidelines() -> dict:
    with open(GUIDELINES_PATH, encoding="utf-8") as f:
        return json.load(f)


def _find_line_number(content: str, needle: str) -> int:
    """Best-effort 1-based line number for a snippet."""
    idx = content.lower().find(needle.lower())
    if idx == -1:
        return 0
    return content[:idx].count("\n") + 1


def check_banned_terms(content: str, guidelines: dict) -> list[Issue]:
    issues: list[Issue] = []
    for entry in guidelines.get("banned_terms", []):
        term = entry["term"]
        # word-boundary match, case-insensitive
        pattern = rf"\b{re.escape(term)}\b"
        for match in re.finditer(pattern, content, flags=re.IGNORECASE):
            issues.append(Issue(
                category="terminology",
                severity=entry.get("severity", "medium"),
                description=f"Banned term '{term}'",
                evidence=match.group(0),
                suggestion=entry.get("as_instead", "Remove or rephrase") +
                           f" — {entry.get('reason', '')}",
                line_hint=_find_line_number(content, match.group(0)),
            ))
    return issues


def check_readability(content: str, guidelines: dict) -> tuple[list[Issue], dict]:
    issues: list[Issue] = []
    rules = guidelines.get("readability", {})

    # Strip markdown headers/syntax for prose analysis
    prose = re.sub(r"^#+\s*", "", content, flags=re.MULTILINE)
    prose = re.sub(r"[*_`>#\-]", "", prose)

    sentences = [s.strip() for s in re.split(r"[.!?]+", prose) if s.strip()]
    words_per_sentence = [len(s.split()) for s in sentences]
    avg_len = statistics.mean(words_per_sentence) if words_per_sentence else 0

    max_len = rules.get("max_avg_sentence_length", 25)
    if avg_len > max_len:
        issues.append(Issue(
            category="readability",
            severity="medium",
            description=f"Average sentence length {avg_len:.0f} words exceeds limit of {max_len}",
            evidence=f"{len(sentences)} sentences analyzed",
            suggestion="Break long sentences into shorter, punchier ones",
        ))

    # Flag individual runaway sentences
    for s, wc in zip(sentences, words_per_sentence):
        if wc > max_len * 1.6:
            issues.append(Issue(
                category="readability",
                severity="low",
                description=f"Run-on sentence ({wc} words)",
                evidence=(s[:80] + "…") if len(s) > 80 else s,
                suggestion="Split into two sentences",
                line_hint=_find_line_number(content, s[:30]),
            ))

    metrics = {
        "word_count": len(prose.split()),
        "sentence_count": len(sentences),
        "avg_sentence_length": round(avg_len, 1),
    }
    return issues, metrics


def check_unverifiable_claims(content: str, guidelines: dict) -> list[Issue]:
    """Flags percentage/stat claims that lack a source citation nearby."""
    issues: list[Issue] = []
    disclaimer_rules = guidelines.get("required_disclaimers", {})
    if "performance_claims" not in disclaimer_rules:
        return issues

    # percentages like "97%" or "97 percent"
    for match in re.finditer(r"\b\d{1,3}(\.\d+)?\s?(%|percent)\b", content, flags=re.IGNORECASE):
        window = content[max(0, match.start() - 100): match.end() + 100].lower()
        has_source = any(k in window for k in ("source:", "according to", "study", "survey", "results may vary"))
        if not has_source:
            issues.append(Issue(
                category="claims",
                severity="high",
                description=f"Unsourced statistic '{match.group(0)}'",
                evidence=content[max(0, match.start() - 40): match.end() + 40].strip(),
                suggestion="Add a source citation or a 'results may vary' note",
                line_hint=_find_line_number(content, match.group(0)),
            ))
    return issues


def check_seo(content: str, guidelines: dict) -> tuple[list[Issue], dict]:
    issues: list[Issue] = []
    seo = guidelines.get("seo", {})
    title_max = seo.get("title_max_length", 60)

    # First markdown H1 is treated as the page title
    title_match = re.search(r"^#\s+(.+)$", content, flags=re.MULTILINE)
    title = title_match.group(1).strip() if title_match else ""
    if title and len(title) > title_max:
        issues.append(Issue(
            category="seo",
            severity="low",
            description=f"Title is {len(title)} chars (max {title_max})",
            evidence=title,
            suggestion=f"Shorten title to under {title_max} characters",
            line_hint=1,
        ))

    metrics = {"title": title, "title_length": len(title)}
    return issues, metrics


# ---------------------------------------------------------------------------
# LLM layer (optional — degrades gracefully without a key)
# ---------------------------------------------------------------------------

LLM_SYSTEM_PROMPT = """You are a brand compliance reviewer for enterprise marketing content.
Analyze the given content against the provided brand guidelines.
Return ONLY valid JSON (no markdown fences) with this exact shape:
{
  "tone_assessment": "one sentence",
  "issues": [
    {"category": "tone|claims|inclusivity|clarity", "severity": "high|medium|low",
     "description": "...", "evidence": "...", "suggestion": "..."}
  ],
  "strengths": ["..."]
}
Keep issues factual and specific. Max 8 issues."""

VALID_LLM_CATEGORIES = {"tone", "claims", "inclusivity", "clarity"}


def llm_review(content: str, guidelines: dict, api_key: str, model: str) -> dict | None:
    """Call the LLM for tone/claims analysis. Returns parsed JSON or None."""
    try:
        import google.generativeai as genai
    except ImportError:
        return None

    try:
        genai.configure(api_key=api_key)
        llm = genai.GenerativeModel(model)
        prompt = (
            f"Brand guidelines:\n{json.dumps(guidelines, indent=2)}\n\n"
            f"Content to review:\n\"\"\"{content[:6000]}\"\"\"\n\n"
            f"{LLM_SYSTEM_PROMPT}"
        )
        resp = llm.generate_content(prompt)
        raw = resp.text.strip()
        # Tolerate markdown fences
        if raw.startswith("```"):
            raw = re.sub(r"^```(json)?\s*|\s*```$", "", raw, flags=re.DOTALL)
        data = json.loads(raw)
        # Sanitize: keep only known categories
        clean = []
        for iss in data.get("issues", []):
            if iss.get("category") in VALID_LLM_CATEGORIES:
                clean.append(Issue(
                    category=iss["category"],
                    severity=iss.get("severity", "medium"),
                    description=iss.get("description", "")[:300],
                    evidence=iss.get("evidence", "")[:200],
                    suggestion=iss.get("suggestion", "")[:300],
                ))
        return {"issues": clean, "tone_assessment": data.get("tone_assessment", ""),
                "strengths": data.get("strengths", [])}
    except Exception:
        # Never let an LLM failure break the audit — rules still ran
        return None


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

SEVERITY_WEIGHTS = {"high": 12, "medium": 7, "low": 3}


def compute_score(issues: list[Issue]) -> int:
    """Start at 100, subtract weighted penalties, floor at 5."""
    penalty = sum(SEVERITY_WEIGHTS.get(i.severity, 5) for i in issues)
    return max(5, 100 - penalty)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def audit_content(content: str, content_name: str = "untitled",
                  api_key: str | None = None, model: str = "gemini-1.5-flash") -> ComplianceReport:
    """Run the full audit: deterministic rules always, LLM when key provided."""
    guidelines = load_guidelines()

    all_issues: list[Issue] = []
    metrics: dict = {}

    # 1. Rules engine (always runs)
    all_issues += check_banned_terms(content, guidelines)
    readability_issues, read_metrics = check_readability(content, guidelines)
    all_issues += readability_issues
    metrics.update(read_metrics)
    all_issues += check_unverifiable_claims(content, guidelines)
    seo_issues, seo_metrics = check_seo(content, guidelines)
    all_issues += seo_issues
    metrics.update(seo_metrics)

    mode = "rules"

    # 2. LLM layer (optional)
    if api_key:
        llm_result = llm_review(content, guidelines, api_key, model)
        if llm_result:
            all_issues += llm_result["issues"]
            metrics["tone_assessment"] = llm_result["tone_assessment"]
            metrics["llm_strengths"] = llm_result["strengths"]
            mode = "rules+llm"

    score = compute_score(all_issues)
    return ComplianceReport(
        content_name=content_name,
        score=score,
        issues=all_issues,
        metrics=metrics,
        mode=mode,
    )
