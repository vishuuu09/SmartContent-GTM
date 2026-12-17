"""
Metadata Intelligence
=====================
Generates CMS-ready metadata for marketing content:
  - Title / description / alt-text suggestions
  - Keyword & taxonomy extraction (mapped to the GTM taxonomy in data/taxonomy.json)
  - SEO metadata with length validation
  - Export as JSON/CSV for bulk import into Adobe CMS / Workfront / SharePoint
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

TAXONOMY_PATH = Path(__file__).parent.parent / "data" / "taxonomy.json"

# Generic marketing stopwords — extend as needed
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "for", "with",
    "our", "we", "your", "you", "is", "are", "was", "were", "be", "been", "that",
    "this", "it", "as", "at", "by", "from", "will", "can", "how", "what", "why",
    "us", "their", "they", "them", "its", "has", "have", "had", "not", "all",
    "more", "most", "than", "then", "into", "about", "across", "today", "get",
}


@dataclass
class MetadataBundle:
    """Everything a CMS bulk-import expects for one asset."""
    suggested_title: str
    meta_description: str
    alt_text: str
    keywords: list[str] = field(default_factory=list)
    taxonomy_tags: dict[str, list[str]] = field(default_factory=dict)
    file_naming_hint: str = ""
    seo_validation: dict[str, str] = field(default_factory=dict)

    def to_cms_row(self) -> dict:
        """Flatten into a single row for CSV export."""
        return {
            "asset_name": self.file_naming_hint,
            "title": self.suggested_title,
            "meta_description": self.meta_description,
            "alt_text": self.alt_text,
            "keywords": "; ".join(self.keywords),
            "content_type": "; ".join(self.taxonomy_tags.get("content_types", [])),
            "industry": "; ".join(self.taxonomy_tags.get("industries", [])),
            "funnel_stage": "; ".join(self.taxonomy_tags.get("funnel_stage", [])),
        }


def load_taxonomy() -> dict:
    with open(TAXONOMY_PATH, encoding="utf-8") as f:
        return json.load(f)


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z][a-z\-']{2,}", text.lower())


def extract_keywords(text: str, top_n: int = 8) -> list[str]:
    """Frequency-based keyword extraction with stopword filtering."""
    tokens = [t for t in _tokenize(text) if t not in STOPWORDS]
    counts = Counter(tokens)
    # Prefer multi-word phrases (bigrams) that appear at least twice
    words = [t for t in tokens if t not in STOPWORDS]
    bigrams = Counter()
    for i in range(len(words) - 1):
        if words[i] != words[i + 1]:
            bigrams[f"{words[i]} {words[i+1]}"] += 1
    phrase_hits = [p for p, c in bigrams.most_common(top_n // 2) if c >= 2]
    single_hits = [w for w, _ in counts.most_common(top_n)]
    seen: set[str] = set()
    ordered: list[str] = []
    for kw in phrase_hits + single_hits:
        if kw not in seen:
            seen.add(kw)
            ordered.append(kw)
    return ordered[:top_n]


def suggest_title(content: str) -> str:
    """First markdown H1 if present, else derive from the first sentence."""
    m = re.search(r"^#\s+(.+)$", content, flags=re.MULTILINE)
    if m:
        return m.group(1).strip()
    first_sentence = re.split(r"[.!?]", content.strip())[0]
    return first_sentence.strip()[:80]


def suggest_meta_description(content: str, max_len: int = 155) -> str:
    """First 1–2 sentences condensed to meta-description length."""
    prose = re.sub(r"^#+\s*", "", content, flags=re.MULTILINE)
    prose = re.sub(r"[*_`>#]", "", prose).strip()
    sentences = re.split(r"(?<=[.!?])\s+", prose)
    desc = ""
    for s in sentences:
        if len(desc) + len(s) + 1 <= max_len:
            desc = (desc + " " + s).strip()
        else:
            break
    return desc or prose[:max_len]


def suggest_alt_text(content: str, asset_name: str) -> str:
    """Alt-text heuristic: title + content type context."""
    title = suggest_title(content)
    base = f"Illustration for '{title}'"[:90]
    if re.search(r"\.(png|jpe?g|gif|webp|svg)$", asset_name, flags=re.IGNORECASE):
        return f"Image: {base}"
    return base


def classify_content(text: str, taxonomy: dict) -> dict[str, list[str]]:
    """Rule-based classifier mapping content to taxonomy buckets via keyword hits."""
    lower = text.lower()
    tags: dict[str, list[str]] = {}

    type_signals = {
        "case-study": ["client", "case study", "success story", "implementation"],
        "whitepaper": ["research", "framework", "methodology", "in-depth"],
        "webinar": ["webinar", "register", "join us live"],
        "email-campaign": ["subject line", "unsubscribe", "dear reader"],
        "blog-post": ["blog", "insights", "tips", "how to"],
        "press-release": ["announces", "press release", "today announced"],
        "landing-page": ["sign up", "get started", "request a demo"],
    }
    matched_types = [t for t, sigs in type_signals.items() if any(s in lower for s in sigs)]
    tags["content_types"] = matched_types[:2] or ["blog-post"]

    for bucket in ("industries", "buyer_persona", "service_line", "campaign", "funnel_stage"):
        tags[bucket] = [v for v in taxonomy.get(bucket, []) if v.replace("-", " ") in lower][:3]

    return tags


def file_naming_hint(title: str, content_type: str = "asset") -> str:
    """Kebab-case filename suggestion — matches common DAM naming conventions."""
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:50]
    return f"{content_type}-{slug}"


def validate_seo(title: str, meta_description: str) -> dict[str, str]:
    """Length validation with pass/fail per field."""
    return {
        "title": "PASS" if len(title) <= 60 else f"FAIL ({len(title)} chars, max 60)",
        "meta_description": "PASS" if len(meta_description) <= 155
                            else f"FAIL ({len(meta_description)} chars, max 155)",
    }


def build_metadata(content: str, asset_name: str = "asset") -> MetadataBundle:
    """One-call entry point: full metadata bundle for a piece of content."""
    taxonomy = load_taxonomy()

    title = suggest_title(content)
    desc = suggest_meta_description(content)
    keywords = extract_keywords(content)
    tags = classify_content(content, taxonomy)
    naming = file_naming_hint(title, tags["content_types"][0])

    return MetadataBundle(
        suggested_title=title,
        meta_description=desc,
        alt_text=suggest_alt_text(content, asset_name),
        keywords=keywords,
        taxonomy_tags=tags,
        file_naming_hint=naming,
        seo_validation=validate_seo(title, desc),
    )
