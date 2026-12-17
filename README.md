# SmartContent-GTM 🚀

> **GenAI-Powered Content Supply Chain for Go-to-Market Teams**

SmartContent-GTM is an AI-driven content operations platform that helps GTM (Go-to-Market) and Demand Generation teams **create, govern, and publish marketing content at scale** — while automatically enforcing brand identity, metadata standards, and content health.

Built to demonstrate the intersection of **GenAI + Content Management + Web Publishing** — the exact workflow used by global content teams at firms like EY, Deloitte, and Accenture.

---

## 🎯 The Problem It Solves

Global GTM content teams face three recurring pain points:

| Pain Point | How SmartContent-GTM Solves It |
|---|---|
| **Brand drift** — content that violates brand voice/visual identity | AI **Brand Compliance Agent** audits every asset before publishing |
| **Metadata chaos** — assets misfiled or missing metadata in CMS | **Metadata Intelligence** auto-generates tags, taxonomy, and file names |
| **Slow publishing** — same content re-formatted for every channel | **Multi-Channel Publisher** reformats one asset into Web / Email / Social variants |
| **Stale content** — outdated assets silently hurting SEO & trust | **Content Health Monitor** flags assets past review-by dates |

---

## ✨ Core Modules

### 1. Brand Compliance Agent 🛡️
An LLM-powered reviewer that scores marketing copy against defined brand guidelines:
- **Tone of Voice analysis** — detects jargon, passive voice, unapproved claims
- **Terminology guardrails** — flags unapproved product names, outdated terms
- **Readability scoring** — ensures copy meets accessibility standards
- Returns a **0–100 compliance score** with line-by-line remediation suggestions

### 2. Metadata Intelligence 🏷️
Automatically generates CMS-ready metadata for any asset:
- Title, description, and alt-text generation
- Keyword/taxonomy extraction mapped to a GTM taxonomy
- SEO metadata suggestions
- Exports as **CSV/JSON** ready for bulk import into Adobe CMS / Workfront / SharePoint

### 3. Multi-Channel Publisher 📤
One source asset → many channel-ready outputs:
- **Web page** (HTML template with SEO metadata)
- **Email** (plain-text + HTML variant with subject-line options)
- **Social** (LinkedIn/X character-optimized variants)
- Template-based so the same logic maps to real CMS page templates

### 4. Content Health Monitor 📊
A dashboard view of the "trusted content collection":
- Review-by-date tracking with overdue flags
- Compliance score history per asset
- Content aging & freshness indicators
- Exportable audit report

---

## 🏗️ Architecture

```text
┌─────────────────────────────────────────────────────────┐
│                   Content Ingestion                     │
│      (markdown / docx / html / plain text upload)       │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│                GenAI Processing Core                    │
│  ┌──────────────┐ ┌──────────────┐ ┌────────────────┐   │
│  │ Brand        │ │ Metadata     │ │ Channel        │   │
│  │ Compliance   │ │ Intelligence │ │ Transformer    │   │
│  │ Agent (LLM)  │ │ (LLM + rules)│ │ (templates+LLM)│   │
│  └──────────────┘ └──────────────┘ └────────────────┘   │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│              Content Health Dashboard                   │
│   (Streamlit) — scores, flags, exports, audit trail     │
└─────────────────────────────────────────────────────────┘
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **Frontend / Dashboard** | Streamlit |
| **GenAI Core** | Google Gemini API (pluggable: OpenAI, Ollama) |
| **Rules Engine** | Custom Python (readability, terminology, SEO rules) |
| **Data / Export** | Pandas, JSON, CSV |
| **Testing** | Pytest (8 automated tests, CI-enforced) |
| **CI/CD** | GitHub Actions |
| **Content Formats** | Markdown, HTML, DOCX |

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- A Gemini API key (free tier works) — get one at [Google AI Studio](https://aistudio.google.com/)

### Install
```bash
git clone https://github.com/vishuuu09/SmartContent-GTM.git
cd SmartContent-GTM
pip install -r requirements.txt
```

### Configure
```bash
# Copy the example env file and add your key
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=your_key_here
```
> ⚠️ **Security:** Never commit a real API key to GitHub. `.env` is gitignored — only `.env.example` (with placeholder values) is safe to push.


### Run
```bash
streamlit run app.py
```

Then open `http://localhost:8501` in your browser.

---

## 📁 Project Structure

```
SmartContent-GTM/
├── app.py                  # Streamlit dashboard (main entry point)
├── core/
│   ├── __init__.py
│   ├── compliance.py       # Brand Compliance Agent
│   ├── metadata.py         # Metadata Intelligence engine
│   ├── publisher.py        # Multi-channel publisher
│   └── health.py           # Content Health Monitor logic
├── data/
│   ├── brand_guidelines.json   # Brand voice rules & terminology
│   ├── taxonomy.json           # GTM content taxonomy
│   └── sample_content/         # Demo assets for testing
├── tests/
│   └── test_compliance.py  # 8 automated tests (rules engine coverage)
├── .github/workflows/ci.yml    # GitHub Actions CI (tests + compile check)
├── requirements.txt
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## 🧪 Tests & CI

The rules engine is fully covered by automated tests — run locally with:

```bash
pytest tests/ -v
```

GitHub Actions runs the suite on every push/PR, so the compliance logic is
verified continuously (in CI the LLM layer is disabled to keep runs
deterministic and key-free).

---

## 🎬 Demo Workflow

1. **Upload** a draft blog post / campaign copy
2. **Audit** → Brand Compliance Agent scores it (e.g., `82/100`) with fixes
3. **Enrich** → Metadata Intelligence generates CMS metadata
4. **Publish** → Multi-Channel Publisher outputs Web/Email/Social variants
5. **Track** → Content Health Monitor logs the asset into the collection dashboard

---

## 💡 Why This Project Matters

Modern GTM teams (like EY's Demand Generation function) manage thousands of assets across CMS platforms. This project demonstrates:

- **Content operations thinking** — treating content as a supply chain, not just documents
- **GenAI applied to real workflows** — not a chatbot wrapper, but governed automation
- **Brand governance at scale** — the #1 concern of enterprise content teams
- **CMS-ready outputs** — metadata and templates designed for real-world import

---

## 📌 Roadmap

- [ ] DOCX/PDF ingestion (python-docx, pypdf)
- [ ] Adobe Workfront / SharePoint API connector (mock mode)
- [ ] Multi-language compliance (Spanish, German)
- [ ] A/B subject-line generation for email variants
- [ ] Content similarity detection (dedupe stale assets)

---

## 📄 License

MIT License — see [LICENSE](LICENSE)
