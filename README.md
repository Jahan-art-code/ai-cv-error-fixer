# AI CV Error Detection and Fix It

A complete, presentation-ready **Streamlit** web application that reviews a CV like a recruiter and an ATS, scores it, explains every problem, and produces a corrected version that can be downloaded as `.txt` or `.docx`.

The engine is deliberately **rule-based and transparent** — no API keys, no paid LLM, no data leaving the machine. Every finding can be explained live during a university presentation.

---

## Features

| Area | What the app does |
|---|---|
| **Input** | Upload a PDF or DOCX, paste CV text, or load the built-in broken sample CV |
| **Essential sections** | Detects email, phone, LinkedIn, GitHub, summary, education, skills, experience, and projects |
| **Formatting** | Flags CVs that are too short/long, missing bullets, dense paragraphs, long bullets, ALL CAPS, and missing dates |
| **Language** | Curated spelling checks, grammar patterns, first-person pronouns, passive voice, clichés, long sentences, punctuation spacing |
| **Action verbs** | Finds weak phrases ("responsible for", "worked on", "helped with") and measures strong-verb coverage |
| **ATS** | Extracts keywords from an optional job description, calculates match %, lists missing keywords, validates standard headings |
| **Health score** | 0–100 overall score plus a score for five weighted categories |
| **Severity** | Every finding is grouped into **Critical**, **Warning**, or **Suggestion** |
| **Fix It** | Rewrites weak language, repairs email/contact details, adds bullets and standard headings, fills missing sections where possible |
| **Comparison** | Side-by-side Original vs Fixed text with a projected score |
| **Download** | Fixed CV as `.txt` or clean, ATS-friendly `.docx` |
| **Demo mode** | One-click **Load Sample CV with Errors** button that automatically analyzes the sample |

---

## Project structure

```text
AI_CV_ERROR_FIXER/
├── app.py                  # Streamlit UI: input, dashboard, tabs, downloads
├── analyzer.py             # Detection, scoring, ATS matching, auto-fix, DOCX export
├── requirements.txt        # Python dependencies
├── README.md               # This file
└── .streamlit/
    └── config.toml         # Light theme, upload limit, privacy-friendly settings
```

`analyzer.py` is split into clearly labelled sections:

1. Data models (`Issue`, `AnalysisResult`, `FixResult`)
2. Configuration dictionaries (sections, spelling, weak verbs, keywords)
3. Text and upload helpers
4. ATS keyword extraction
5. Detection helpers
6. Main `analyze_cv()` routine
7. Auto-fix helpers and `fix_cv()`
8. DOCX builder

---

## Quick start

### Requirements

- Python **3.10 or newer**
- pip

### Windows (PowerShell)

```powershell
cd C:\Users\DOEL\OneDrive\Documents\AI_CV_ERROR_FIXER
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### macOS / Linux

```bash
cd AI_CV_ERROR_FIXER
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Streamlit opens `http://localhost:8501`.

---

## Live presentation script (about 5 minutes)

1. **Open the app.** Point out the health score, categories, and "runs locally" badge.
2. **Click `Load Sample CV with Errors`** in the sidebar (or in the centre of the landing page).
   - The app loads and analyzes the sample automatically.
   - Expected result: a low score (around **56/100**) with **3 Critical**, several **Warnings**, and a few **Suggestions**.
3. **Open the `Issues` tab.**
   - Show the malformed email (`gmail,com`), missing phone, missing LinkedIn/GitHub.
   - Expand a critical issue: each card explains the problem, shows evidence, and gives a fix.
   - Show "No bullet points found" and the weak language findings.
4. **Open the `ATS Keywords` tab.**
   - Without a job description, show the ATS readiness checklist and detected keywords.
   - Paste a job advert in the sidebar (for example a junior software engineer role), click **Analyze CV**, and reopen the tab.
   - Show matched vs missing keywords and the coverage percentage.
5. **Open the `Fix It` tab.**
   - Show the original → fixed score banner (sample typically jumps to about **96**).
   - Compare Original vs Fixed side by side.
   - Point out repaired email, added contact placeholders, bullet points, stronger verbs, fixed spelling, and ATS headings.
   - Show **What the fixer changed** and the honest **manual actions** list (placeholders, metrics, proofreading).
6. **Download the fixed CV** as `.txt` and `.docx`.
7. **Open the `Methodology` tab** to explain the scoring model and why a transparent rule-based approach is useful.

> The projected score is intentionally an estimate. The fixed CV still contains bracketed placeholders until the user replaces them, and it never invents achievements or metrics.

---

## How the score works

Five weighted categories:

| Category | Weight |
|---|---:|
| Contact & Essentials | 30% |
| Formatting & Readability | 20% |
| Language & Grammar | 20% |
| Action Verbs & Impact | 15% |
| ATS & Keywords | 15% |

Each category starts at **100**. Findings subtract points inside their category:

- **Critical:** −30
- **Warning:** −12
- **Suggestion:** −4
- Category floor: 0
- Overall score: weighted sum, rounded to an integer

Score bands:

| Score | Verdict |
|---:|---|
| 85–100 | Excellent |
| 70–84 | Good |
| 50–69 | Needs work |
| 0–49 | High risk |

The sample starts around **56** and projects to around **96** after the automatic fix. Exact numbers can shift slightly when rules or the sample are edited.

---

## What the auto-fixer changes

The fixer is conservative and explainable:

- Repairs malformed emails such as `john.doe@gmail,com`.
- Adds clearly marked placeholders for missing phone / LinkedIn / GitHub.
- Corrects curated spelling mistakes.
- Replaces weak phrases with action verbs (`worked on` → `Delivered`, `responsible for developing` → `Developed`).
- Rewrites detected passive constructions (`It was created by me and 2 others` → `Co-created it with 2 others`).
- Removes first-person wording and converts the opening paragraph into a summary.
- Replaces clichés (`hard working` → `diligent`).
- Converts experience/project paragraphs into bullet points.
- Standardises headings (`WORK EXPERIANCE` → `EXPERIENCE`).
- Fixes technology capitalisation (`python` → `Python`, `sql` → `SQL`).
- Generates a summary and missing sections when the CV has enough information.
- Never invents numbers, employers, degrees, or skills.

Every automatic change appears in the **What the fixer changed** list. Anything that needs human judgement appears in **What you should still do**.

---

## ATS keyword matching

1. Paste a job description in the sidebar.
2. The app extracts up to 18 meaningful keywords and phrases, filtering common job-advert filler.
3. Known technologies and skills receive priority (Python, SQL, React, Docker, project management, etc.).
4. The CV is compared case-insensitively with simple aliases (`js` ↔ `JavaScript`, `ml` ↔ `machine learning`).
5. Coverage and missing keywords are displayed in the ATS tab.

The matching is literal by design: it shows what an ATS may search for, not a semantic judgement of your experience. Only add keywords that are true.

---

## Supported uploads

- **PDF:** text-based PDFs via `pypdf`.
- **DOCX:** paragraphs and tables via `python-docx`.
- Scanned image PDFs have no selectable text. Run OCR first or paste the text.

Upload size is limited to 10 MB in `.streamlit/config.toml`.

---

## Customising the engine

Most rules are plain data at the top of `analyzer.py`:

- `SECTION_ALIASES` — recognised section headings
- `SPELLING` — spelling correction dictionary
- `WEAK_PHRASES` / `STRONG_VERBS` — action-verb rules
- `KNOWN_KEYWORDS` — ATS keyword vocabulary
- `CATEGORIES` / `SEVERITY_WEIGHTS` — scoring model
- `SAMPLE_CV` — the broken demo CV

Add your own misspellings, keywords, or section names and rerun the app. No retraining is required.

---

## Privacy and limitations

- Analysis is performed locally in the Streamlit process. No CV text is sent to an external API.
- Streamlit session state is in memory; restarting the server clears it.
- This is a rule-based assistant, not a generative AI model. It cannot verify truthfulness or fully rewrite meaning.
- ATS behaviour differs between vendors; use the keyword report as guidance, not a guarantee.
- Always proofread the fixed CV before sending it.

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `python` is not recognised | Install Python 3.10+ and tick **Add Python to PATH**, or use the `py` launcher |
| `streamlit` is not recognised | Activate the virtual environment and run `pip install -r requirements.txt` |
| PDF has no readable text | The PDF is probably scanned; use OCR or paste the text |
| DOCX download missing | Confirm `python-docx` installed: `pip install python-docx` |
| Port already in use | `streamlit run app.py --server.port 8502` |
| PowerShell activation blocked | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |

---

## Tech stack

- Python 3.12 (works on 3.10+)
- Streamlit
- pypdf
- python-docx
- Standard library: `re`, `dataclasses`, `collections`, `hashlib`, `io`

Built for a university presentation: clean modules, deterministic output, and every rule visible in the source.
