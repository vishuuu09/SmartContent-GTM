"""
Multi-Channel Publisher
=======================
Transforms one source content asset into channel-ready variants:
  - Web page (HTML with SEO meta tags)
  - Email (HTML + plain text with subject-line options)
  - Social (LinkedIn / X variants with character optimization)

Template-driven so the same logic maps onto real CMS page templates.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

from core.metadata import build_metadata, MetadataBundle


@dataclass
class ChannelVariant:
    channel: str          # "web" | "email" | "linkedin" | "x"
    subject: str = ""     # for email
    body: str = ""
    char_count: int = 0
    within_limits: bool = True


@dataclass
class PublishBundle:
    source_name: str
    metadata: MetadataBundle
    variants: list[ChannelVariant] = field(default_factory=list)


# Channel constraints (real-world limits)
CHANNEL_LIMITS = {
    "linkedin": 3000,
    "x": 280,
}

SUBJECT_OPTIONS = [
    "New: {title}",
    "{title} — what you need to know",
    "Insights for your team: {title}",
]


def _strip_markdown(text: str) -> str:
    text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_`>#]", "", text)
    return text.strip()


def _paragraphs(content: str) -> list[str]:
    prose = _strip_markdown(content)
    return [p.strip() for p in prose.split("\n\n") if p.strip()]


# ---------------------------------------------------------------------------
# Channel builders
# ---------------------------------------------------------------------------

def build_web_page(content: str, meta: MetadataBundle) -> str:
    """Full HTML page with SEO meta tags, ready for CMS template drop-in."""
    paragraphs = _paragraphs(content)
    body_html = "\n".join(f"    <p>{html.escape(p)}</p>" for p in paragraphs[1:])
    h1 = html.escape(meta.suggested_title)

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{h1}</title>
  <meta name="description" content="{html.escape(meta.meta_description)}">
  <meta name="keywords" content="{html.escape(', '.join(meta.keywords))}">
  <meta property="og:title" content="{h1}">
  <meta property="og:description" content="{html.escape(meta.meta_description)}">
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 720px; margin: 2rem auto;
           line-height: 1.6; color: #1a1a2e; }}
    h1 {{ color: #2e2e54; }}
  </style>
</head>
<body>
  <article>
    <h1>{h1}</h1>
{body_html}
  </article>
</body>
</html>"""


def build_email(content: str, meta: MetadataBundle) -> list[ChannelVariant]:
    """Email variant: subject-line options + HTML body + plain text."""
    paragraphs = _paragraphs(content)
    intro = paragraphs[1] if len(paragraphs) > 1 else meta.meta_description
    cta = "Read the full insight →"

    html_body = f"""<table role="presentation" width="100%" cellpadding="0" cellspacing="0">
  <tr><td style="font-family:Arial,sans-serif; font-size:16px; line-height:1.6;">
    <p>{html.escape(intro)}</p>
    <p><a href="https://example.com/landing" style="background:#2e2e54; color:#fff;
       padding:10px 18px; text-decoration:none; border-radius:4px;">{cta}</a></p>
  </td></tr>
</table>"""

    plain = f"{intro}\n\n{cta}: https://example.com/landing"

    variants = []
    for tpl in SUBJECT_OPTIONS:
        subject = tpl.format(title=meta.suggested_title)[:150]
        variants.append(ChannelVariant(
            channel="email",
            subject=subject,
            body=html_body,
            char_count=len(plain),
        ))
    # attach the plain-text body to the first variant for export
    variants[0].body = plain
    return variants


def build_social(content: str, meta: MetadataBundle) -> list[ChannelVariant]:
    """Social variants with real channel character limits enforced."""
    paragraphs = _paragraphs(content)
    hook = paragraphs[1] if len(paragraphs) > 1 else meta.meta_description

    variants = []
    for channel, limit in CHANNEL_LIMITS.items():
        tag_str = " ".join(f"#{k.replace(' ', '')}" for k in meta.keywords[:3])
        base = f"{hook}\n\n{tag_str}"
        if len(base) > limit:
            base = base[: limit - 1] + "…"
        variants.append(ChannelVariant(
            channel=channel,
            body=base,
            char_count=len(base),
            within_limits=len(base) <= limit,
        ))
    return variants


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def publish_everywhere(content: str, source_name: str = "asset") -> PublishBundle:
    """Generate all channel variants in one call."""
    meta = build_metadata(content, source_name)
    bundle = PublishBundle(source_name=source_name, metadata=meta)
    bundle.variants += build_email(content, meta)
    bundle.variants += build_social(content, meta)
    return bundle
