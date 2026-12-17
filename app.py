"""
SmartContent-GTM — GenAI Content Supply Chain Dashboard
=======================================================
Streamlit UI for the four core modules:
  1. Brand Compliance Agent  — audit content against brand guidelines
  2. Metadata Intelligence   — generate CMS-ready metadata
  3. Multi-Channel Publisher — web/email/social variants
  4. Content Health Monitor  — collection dashboard + exports

State-handling notes:
  - Widget values are only ever written from `on_click` callbacks, which run
    BEFORE widgets are instantiated on the next script run. Writing to
    st.session_state.<widget_key> after instantiation raises
    StreamlitAPIException — this app avoids that pattern entirely.
  - The audit (potentially LLM-backed) runs only on explicit request or right
    after the sample loader, never on every keystroke.
"""

import hashlib
import json
import os

import pandas as pd
import streamlit as st

from core.compliance import audit_content, load_guidelines, ComplianceReport
from core.metadata import build_metadata
from core.publisher import publish_everywhere, build_web_page
from core.health import ContentCollection

# ---------------------------------------------------------------------------
# Page config & helpers
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="SmartContent-GTM",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded",
)

SAMPLE_PATH = "data/sample_content/draft_blog_post.md"
SEV_RANK = {"high": 0, "medium": 1, "low": 2}
SEV_BADGE = {"high": "🔴 HIGH", "medium": "🟠 MEDIUM", "low": "🟡 LOW"}


def _load_api_key() -> str | None:
    """1. .env file (via python-dotenv), 2. process env, 3. sidebar input."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key and not key.startswith("your_"):
        return key
    return None


# ---------------------------------------------------------------------------
# Callbacks — safe places to update widget-backed session state
# ---------------------------------------------------------------------------

def _load_sample_content() -> None:
    """Load the demo draft into the editor and auto-run the audit.

    Runs as an on_click callback: executes before widgets are instantiated
    on the rerun, so assigning st.session_state["content_input"] is allowed.
    """
    try:
        with open(SAMPLE_PATH, encoding="utf-8") as f:
            st.session_state["content_input"] = f.read()
        st.session_state["name_input"] = "draft_blog_post"
        st.session_state["auto_audit"] = True   # run the audit once on next pass
    except FileNotFoundError:
        st.session_state["sample_missing"] = True


def _clear_collection() -> None:
    """Reset the content collection (callback — no manual rerun needed)."""
    st.session_state.collection = ContentCollection()
    st.session_state.collection.save()


# ---------------------------------------------------------------------------
# State init
# ---------------------------------------------------------------------------

if "collection" not in st.session_state:
    st.session_state.collection = ContentCollection.load()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

st.sidebar.title("🚀 SmartContent-GTM")
st.sidebar.caption("GenAI Content Supply Chain for GTM teams")

api_key_input = st.sidebar.text_input(
    "Gemini API Key (optional)", value="", type="password",
    help="Without a key, the deterministic rules engine still runs. "
         "With a key, LLM tone/claims analysis is added.",
)
if api_key_input:
    st.session_state["api_key"] = api_key_input
elif not api_key_input and "api_key" in st.session_state:
    del st.session_state["api_key"]

model = st.sidebar.selectbox("Model", ["gemini-1.5-flash", "gemini-1.5-pro"], index=0)

key_detected = bool(st.session_state.get("api_key") or _load_api_key())
st.sidebar.markdown(
    "🔑 **AI tone analysis:** " + ("enabled" if key_detected else "off — rules engine only")
)

st.sidebar.divider()
st.sidebar.markdown("**Collection Health**")
summary = st.session_state.collection.summary()
if summary.get("total"):
    c1, c2, c3 = st.sidebar.columns(3)
    c1.metric("Assets", summary["total"])
    c2.metric("Avg score", summary["avg_score"])
    c3.metric("Overdue", summary["overdue"],
              delta="⚠️" if summary["overdue"] else None)
else:
    st.sidebar.caption("No assets yet — audit something first!")

# ---------------------------------------------------------------------------
# Content input
# ---------------------------------------------------------------------------

st.title("🚀 SmartContent-GTM")
st.markdown("### GenAI-Powered Content Supply Chain")
st.caption("Audit → Enrich → Publish → Track — one workflow for GTM content operations.")

input_tab, sample_tab = st.tabs(["✍️ Your Content", "📋 Load Sample"])

with input_tab:
    content = st.text_area(
        "Paste your marketing content (markdown supported)",
        height=250,
        placeholder="# Your Title\n\nPaste campaign copy, blog drafts, or landing page text here…",
        key="content_input",
    )
    content_name = st.text_input("Asset name", value="my-campaign", key="name_input")

with sample_tab:
    st.markdown("Load a deliberately non-compliant draft to see the audit in action:")
    st.button(
        "📂 Load sample draft (banned terms & unsourced stats)",
        on_click=_load_sample_content,
        key="load_sample",
        help=f"Loads {SAMPLE_PATH} and runs the audit automatically",
    )

if st.session_state.pop("sample_missing", False):
    st.error(f"Sample file not found at `{SAMPLE_PATH}`.")

content_hash = hashlib.sha256((content or "").encode("utf-8")).hexdigest()[:12]

# ---------------------------------------------------------------------------
# Main workflow tabs
# ---------------------------------------------------------------------------

audit_tab, meta_tab, pub_tab, health_tab = st.tabs(
    ["🛡️ Brand Audit", "🏷️ Metadata", "📤 Publish", "📊 Collection Health"])

if not (content or "").strip():
    st.info("👈 Paste content or load the sample above to activate the workflow.")
    for t in (audit_tab, meta_tab, pub_tab):
        t.caption("Waiting for content…")
    st.stop()

key = st.session_state.get("api_key") or _load_api_key()

# ===========================================================================
# Tab 1: Brand Audit
# ===========================================================================

with audit_tab:
    col_a, col_b = st.columns([3, 1])
    with col_a:
        st.markdown("#### Brand Compliance Agent")
    with col_b:
        run_audit = st.button("🔍 Run Audit", type="primary", use_container_width=True)

    # Run only on explicit request or right after the sample loader.
    if run_audit or st.session_state.pop("auto_audit", False):
        with st.spinner("Auditing…"):
            st.session_state["last_audit"] = audit_content(
                content, content_name, api_key=key, model=model)
        st.session_state["last_audit_hash"] = content_hash

    report: ComplianceReport | None = st.session_state.get("last_audit")

    if report is None:
        st.info("Click **Run Audit** to analyze this content.")
    else:
        if st.session_state.get("last_audit_hash") != content_hash:
            st.warning("Content changed since the last audit — re-run for fresh results.")

        # --- Score header ---
        gcol1, gcol2, gcol3 = st.columns(3)
        gcol1.metric("Compliance Score", f"{report.score}/100",
                     report.verdict.split("—")[0].strip())
        gcol2.metric("Issues Found", len(report.issues))
        gcol3.metric("Analysis Mode", report.mode)

        score_color = ("#22c55e" if report.score >= 90
                       else "#f59e0b" if report.score >= 70 else "#ef4444")
        st.markdown(
            f"""
            <div style="background:#e5e7eb; border-radius:8px; height:14px;
                        overflow:hidden; margin:8px 0 16px 0;">
              <div style="background:{score_color}; width:{report.score}%; height:100%;
                          border-radius:8px; transition:width .4s;"></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # --- Issues table ---
        if report.issues:
            st.markdown("##### Issues & Suggested Fixes")
            sorted_issues = sorted(report.issues, key=lambda i: SEV_RANK.get(i.severity, 3))
            rows = [{
                "Severity": SEV_BADGE.get(i.severity, i.severity.upper()),
                "Category": i.category.title(),
                "Issue": i.description,
                "Location": f"line {i.line_hint}" if i.line_hint else "—",
                "Evidence": (i.evidence[:60] + "…") if len(i.evidence) > 60 else i.evidence,
                "Suggestion": i.suggestion,
            } for i in sorted_issues]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, height=280)

            st.download_button(
                "⬇️ Download audit report (JSON)",
                data=json.dumps(report.to_dict(), indent=2),
                file_name=f"audit_{content_name}.json",
                mime="application/json",
            )
        else:
            st.success("✅ No issues found — publish ready!")

        # --- LLM-only extras ---
        if "tone_assessment" in report.metrics:
            st.markdown("##### 🤖 AI Tone Assessment")
            st.info(report.metrics["tone_assessment"])
        if report.metrics.get("llm_strengths"):
            st.markdown("##### Strengths")
            for s in report.metrics["llm_strengths"]:
                st.markdown(f"- {s}")

        # --- Register to collection ---
        st.divider()
        reg_col1, reg_col2, reg_col3 = st.columns([2, 1, 1])
        with reg_col1:
            ctype = st.selectbox(
                "Content type",
                ["blog-post", "case-study", "whitepaper", "landing-page",
                 "email-campaign", "social-post"],
                key="reg_type")
        with reg_col2:
            owner = st.text_input("Owner", value="you", key="reg_owner")
        with reg_col3:
            if st.button("➕ Add to Collection", use_container_width=True, key="reg_btn"):
                rec = st.session_state.collection.register_from_report(
                    report, content_type=ctype, owner=owner)
                st.session_state.collection.save()
                st.success(f"Registered as {rec.asset_id} ({rec.health_status})")

        # --- Guidelines transparency ---
        with st.expander("📖 Brand guidelines in effect"):
            gl = load_guidelines()
            st.markdown(f"**Tone:** {gl['voice']['tone']}")
            st.markdown(f"**Banned terms tracked:** {len(gl['banned_terms'])}")
            st.markdown(f"**Max avg sentence length:** "
                        f"{gl['readability']['max_avg_sentence_length']} words")
            st.markdown(f"**Title limit:** {gl['seo']['title_max_length']} chars · "
                        f"**Meta description limit:** "
                        f"{gl['seo']['meta_description_max_length']} chars")

# ===========================================================================
# Tab 2: Metadata
# ===========================================================================

with meta_tab:
    st.markdown("#### Metadata Intelligence")
    st.caption("Auto-generates CMS-ready metadata mapped to your GTM taxonomy. "
               "Export formats align with Adobe CMS / Workfront / SharePoint "
               "bulk-import conventions.")

    meta = build_metadata(content, content_name)

    mcol1, mcol2 = st.columns(2)
    with mcol1:
        st.markdown("##### Suggested Title")
        st.code(meta.suggested_title, language=None)
        st.markdown("##### Meta Description")
        st.code(meta.meta_description, language=None)
        st.markdown("##### Alt Text")
        st.code(meta.alt_text, language=None)
        st.markdown("##### File Naming (DAM convention)")
        st.code(meta.file_naming_hint, language=None)

    with mcol2:
        st.markdown("##### Keywords")
        st.write(", ".join(f"`{k}`" for k in meta.keywords))
        st.markdown("##### Taxonomy Tags")
        for bucket, tags in meta.taxonomy_tags.items():
            if tags:
                st.markdown(f"**{bucket.replace('_', ' ').title()}:** "
                            + ", ".join(f"`{t}`" for t in tags))
        st.markdown("##### SEO Validation")
        for field_name, status in meta.seo_validation.items():
            icon = "✅" if status == "PASS" else "❌"
            st.markdown(f"{icon} **{field_name.replace('_', ' ').title()}**: {status}")

    st.divider()
    cms_row = meta.to_cms_row()
    st.download_button(
        "⬇️ Export CMS-ready JSON",
        json.dumps(cms_row, indent=2),
        file_name=f"metadata_{content_name}.json",
        mime="application/json",
    )
    st.markdown("##### Bulk-import Record Preview")
    st.code(json.dumps(cms_row, indent=2), language="json")

# ===========================================================================
# Tab 3: Publish
# ===========================================================================

with pub_tab:
    st.markdown("#### Multi-Channel Publisher")
    st.caption("One source asset → channel-ready variants with channel limits enforced.")

    bundle = publish_everywhere(content, content_name)

    st.markdown("##### Generated Variants")
    for v in bundle.variants:
        label = f"📧 {v.subject}" if v.channel == "email" else f"📱 {v.channel.upper()}"
        with st.expander(label):
            if v.channel == "email":
                st.markdown(f"**Subject:** {v.subject}")
                st.markdown("**Plain-text body:**")
                st.code(v.body, language=None)
            else:
                st.code(v.body, language=None)
                st.caption(f"{v.char_count} chars — "
                           + ("within limit ✅" if v.within_limits else "trimmed to fit ⚠️"))

    st.markdown("##### Web Page HTML")
    web_html = build_web_page(content, bundle.metadata)
    st.code(web_html[:1500] + ("\n… (truncated preview)" if len(web_html) > 1500 else ""),
            language="html")

    st.download_button("⬇️ Download web page (HTML)", web_html,
                       file_name=f"{content_name}.html", mime="text/html")

# ===========================================================================
# Tab 4: Collection Health
# ===========================================================================

with health_tab:
    st.markdown("#### Content Health Monitor")
    st.caption("Quarterly-audit style tracking of the trusted content collection.")

    col = st.session_state.collection
    if not col.records:
        st.info("No assets in the collection yet. Run an audit and click "
                "**Add to Collection**.")
    else:
        s = col.summary()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Assets", s["total"])
        m2.metric("Avg Compliance", s["avg_score"])
        m3.metric("Overdue Reviews", s["overdue"])
        m4.metric("Healthy", s["healthy"])

        st.markdown("##### Collection Register")
        df = pd.DataFrame([r.to_dict() for r in col.records])
        st.dataframe(df, use_container_width=True, height=300)

        st.divider()
        e1, e2 = st.columns(2)
        e1.download_button("⬇️ Export audit CSV", col.export_csv(),
                           file_name="content_collection.csv", mime="text/csv")
        e2.download_button("⬇️ Export audit JSON", col.export_json(),
                           file_name="content_collection.json", mime="application/json")

    st.button("🗑️ Clear collection", on_click=_clear_collection, key="clear_btn",
              help="Removes all records from the collection register")
