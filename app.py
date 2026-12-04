"""Streamlit front-end for AI CV Error Detection and Fix It."""

from __future__ import annotations

import hashlib
import html

import streamlit as st

import analyzer

st.set_page_config(
    page_title="AI CV Error Detection & Fix It",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------

st.markdown(
    """
<style>
    html, body, [class*="css"] { font-family: "Segoe UI", system-ui, sans-serif; }
    .stApp {
        background:
            radial-gradient(1100px 500px at 8% -10%, #dbeafe 0%, transparent 55%),
            radial-gradient(900px 450px at 95% 0%, #cffafe 0%, transparent 50%),
            linear-gradient(180deg, #f8faff 0%, #f1f5fd 100%);
    }
    .block-container { padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1200px; }
    header[data-testid="stHeader"] { background: transparent; }
    footer { visibility: hidden; }
    #MainMenu { visibility: hidden; }

    .hero {
        position: relative;
        overflow: hidden;
        border-radius: 26px;
        padding: 34px 38px 30px;
        color: #fff;
        background:
            radial-gradient(600px 260px at 90% 10%, rgba(34,211,238,.35), transparent 60%),
            linear-gradient(120deg, #0b1220 0%, #172554 48%, #0e7490 100%);
        box-shadow: 0 24px 60px rgba(15, 23, 42, .22);
        margin-bottom: 22px;
    }
    .hero::after {
        content: "";
        position: absolute;
        right: -80px; top: -120px;
        width: 340px; height: 340px;
        border-radius: 50%;
        border: 1px solid rgba(255,255,255,.18);
        box-shadow: 0 0 0 40px rgba(255,255,255,.035), 0 0 0 90px rgba(255,255,255,.025);
    }
    .hero-kicker {
        font-size: .72rem; font-weight: 700; letter-spacing: .18em;
        color: #67e8f9; text-transform: uppercase; margin-bottom: 10px;
    }
    .hero h1 {
        font-size: clamp(1.9rem, 3.4vw, 2.9rem);
        line-height: 1.06; letter-spacing: -.035em; margin: 0 0 12px; font-weight: 800;
    }
    .hero h1 span { color: #7dd3fc; }
    .hero p { color: #cbd5e1; max-width: 760px; margin: 0 0 18px; font-size: 1rem; line-height: 1.55; }
    .hero-badges { display: flex; flex-wrap: wrap; gap: 8px; }
    .hero-badges span {
        font-size: .72rem; font-weight: 600; letter-spacing: .02em;
        padding: 5px 11px; border-radius: 999px;
        color: #e0f2fe; background: rgba(255,255,255,.09);
        border: 1px solid rgba(255,255,255,.16);
    }

    .panel {
        background: #fff;
        border: 1px solid #e2e8f0;
        border-radius: 20px;
        padding: 22px 24px;
        box-shadow: 0 12px 32px rgba(15, 23, 42, .055);
        height: 100%;
    }
    .panel-title { font-size: 1.02rem; font-weight: 750; color: #0f172a; margin-bottom: 4px; }
    .muted { color: #64748b; font-size: .86rem; line-height: 1.5; }

    .score-ring {
        --pct: 0; --ring: #2563eb;
        width: 168px; height: 168px; border-radius: 50%;
        margin: 4px auto 12px;
        background: conic-gradient(var(--ring) calc(var(--pct) * 1%), #e8edf5 0);
        display: flex; align-items: center; justify-content: center;
        box-shadow: 0 10px 24px rgba(15,23,42,.08);
    }
    .score-ring-inner {
        width: 132px; height: 132px; border-radius: 50%; background: #fff;
        display: flex; flex-direction: column; align-items: center; justify-content: center;
    }
    .score-big { font-size: 2.7rem; font-weight: 800; line-height: 1; letter-spacing: -.06em; color: #0f172a; }
    .score-denom { font-size: .72rem; color: #94a3b8; font-weight: 600; margin-top: 5px; }
    .score-label { text-align: center; font-weight: 750; font-size: 1.05rem; }
    .score-advice { text-align: center; color: #64748b; font-size: .8rem; line-height: 1.45; margin-top: 6px; }

    .stat-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
    .stat {
        background: #f8fafc; border: 1px solid #e8eef6; border-radius: 14px;
        padding: 12px 14px;
    }
    .stat .num { font-size: 1.35rem; font-weight: 800; color: #0f172a; line-height: 1.1; }
    .stat .lbl { color: #64748b; font-size: .73rem; font-weight: 600; margin-top: 3px; }

    .chips { display: flex; flex-wrap: wrap; gap: 7px; }
    .chip {
        display: inline-flex; align-items: center; gap: 5px;
        padding: 4px 10px; border-radius: 999px;
        font-size: .74rem; font-weight: 650; line-height: 1.3;
        border: 1px solid transparent;
    }
    .chip.critical { background: #fef2f2; color: #b91c1c; border-color: #fecaca; }
    .chip.warning { background: #fffbeb; color: #b45309; border-color: #fde68a; }
    .chip.suggestion { background: #eff6ff; color: #1d4ed8; border-color: #bfdbfe; }
    .chip.ok { background: #f0fdf4; color: #15803d; border-color: #bbf7d0; }
    .chip.neutral { background: #f1f5f9; color: #475569; border-color: #e2e8f0; }

    .bar-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 15px 30px; }
    .bar-head { display: flex; justify-content: space-between; font-size: .79rem; font-weight: 650; color: #334155; margin-bottom: 6px; }
    .bar-head .pct { color: #64748b; font-variant-numeric: tabular-nums; }
    .bar-track { height: 8px; border-radius: 999px; background: #e8edf5; overflow: hidden; }
    .bar-fill { height: 100%; border-radius: 999px; }

    .arrow-banner {
        display: flex; align-items: center; justify-content: center; gap: 26px;
        padding: 20px 18px; margin-bottom: 18px;
        border-radius: 20px; color: #fff;
        background: linear-gradient(120deg, #0f172a, #1e3a8a 60%, #0e7490);
        box-shadow: 0 16px 40px rgba(15,23,42,.18);
    }
    .arrow-banner .score { font-size: 2.2rem; font-weight: 800; line-height: 1; }
    .arrow-banner .small { font-size: .7rem; letter-spacing: .12em; text-transform: uppercase; color: #bae6fd; font-weight: 700; }
    .arrow-banner .arrow { font-size: 1.7rem; color: #67e8f9; }
    .arrow-banner .delta {
        background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.18);
        border-radius: 999px; padding: 6px 12px; font-size: .8rem; font-weight: 700;
    }

    .feature-icon { font-size: 1.7rem; margin-bottom: 8px; }
    .feature-title { font-size: 1rem; font-weight: 750; color: #0f172a; margin-bottom: 5px; }
    .feature-text { color: #64748b; font-size: .84rem; line-height: 1.55; }
    .step {
        display: flex; gap: 12px; align-items: flex-start;
        padding: 13px 15px; border-radius: 14px;
        background: #fff; border: 1px solid #e8eef6;
    }
    .step-num {
        flex: 0 0 26px; height: 26px; width: 26px; border-radius: 8px;
        display: flex; align-items: center; justify-content: center;
        background: #e0edff; color: #1d4ed8; font-weight: 800; font-size: .78rem;
    }
    .step-text { font-size: .83rem; color: #475569; line-height: 1.45; }

    div[data-testid="stExpander"] {
        border: 1px solid #e2e8f0; border-radius: 14px; background: #fff;
        box-shadow: 0 4px 14px rgba(15,23,42,.03);
    }
    div[data-testid="stExpander"] summary { font-weight: 650; }
    div.stButton > button, div.stDownloadButton > button {
        border-radius: 11px; font-weight: 650;
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(120deg, #1d4ed8, #0e7490);
        border: none; box-shadow: 0 8px 20px rgba(37,99,235,.25);
    }
    .section-gap { height: 8px; }
</style>
""",
    unsafe_allow_html=True,
)

HERO_HTML = """
<div class="hero">
    <div class="hero-kicker">AI-powered CV review</div>
    <h1>AI CV Error Detection <span>&amp; Fix It</span></h1>
    <p>
        Upload a resume, paste your CV, or load the demo file. The analyzer checks
        structure, grammar, weak verbs, readability, and ATS keywords, then rewrites
        the CV and gives you a downloadable clean version.
    </p>
    <div class="hero-badges">
        <span>PDF + DOCX</span><span>Health score 0–100</span>
        <span>Critical / Warning / Suggestion</span><span>ATS keyword gaps</span>
        <span>Auto-fix + DOCX download</span><span>Runs locally</span>
    </div>
</div>
"""

SEVERITY_ICONS = {"Critical": "🔴", "Warning": "🟠", "Suggestion": "🔵"}
SEVERITY_COLORS = {"Critical": "#dc2626", "Warning": "#d97706", "Suggestion": "#2563eb"}


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

def _hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def load_sample() -> None:
    """Button callback: load the broken demo CV and analyze it immediately."""
    st.session_state["cv_input"] = analyzer.SAMPLE_CV
    st.session_state["input_mode"] = "Paste text"
    st.session_state["auto_analyze"] = True
    st.session_state.pop("report", None)


def run_analysis(cv_text: str, job_description: str) -> None:
    result = analyzer.analyze_cv(cv_text, job_description)
    fixed = analyzer.fix_cv(cv_text, result)
    projected = analyzer.analyze_cv(fixed.text, job_description)
    st.session_state["report"] = {
        "analysis": result,
        "fixed": fixed,
        "projected": projected,
        "source_hash": _hash(cv_text),
        "jd_hash": _hash(job_description),
        "text": cv_text,
        "jd": job_description,
    }


def chip(text: str, kind: str = "neutral") -> str:
    return f'<span class="chip {kind}">{html.escape(text)}</span>'


def score_color(score: int) -> str:
    if score >= 85:
        return "#16a34a"
    if score >= 70:
        return "#2563eb"
    if score >= 50:
        return "#d97706"
    return "#dc2626"


def render_hero() -> None:
    st.markdown(HERO_HTML, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Sidebar input
# ---------------------------------------------------------------------------

st.sidebar.markdown("### 📄 CV Input")
st.sidebar.button(
    "✨ Load Sample CV with Errors",
    on_click=load_sample,
    width="stretch",
    help="One click loads a broken CV and runs the full analysis.",
)
st.sidebar.caption("Best for the live presentation: no external file needed.")

st.sidebar.radio(
    "Choose an input method",
    ["Paste text", "Upload a file"],
    key="input_mode",
)

cv_text = ""
if st.session_state.get("input_mode", "Paste text") == "Upload a file":
    uploaded_file = st.sidebar.file_uploader(
        "Upload your CV",
        type=["pdf", "docx"],
        help="Text-based PDF or DOCX. Scanned image PDFs need OCR first.",
    )
    if uploaded_file is not None:
        try:
            cv_text = analyzer.extract_text_from_upload(uploaded_file)
            st.sidebar.success(
                f"Extracted {analyzer.word_count(cv_text)} words from {uploaded_file.name}."
            )
            with st.sidebar.expander("Preview extracted text"):
                st.text(cv_text)
        except ValueError as exc:
            st.sidebar.error(str(exc))
else:
    cv_text = st.sidebar.text_area(
        "Paste your CV",
        key="cv_input",
        height=260,
        placeholder="Paste the full text of your resume here...",
    )

job_description = st.sidebar.text_area(
    "Job description (optional)",
    key="jd_input",
    height=150,
    placeholder="Paste a target job advert to unlock ATS keyword matching...",
)

analyze_clicked = st.sidebar.button(
    "🔎 Analyze CV",
    type="primary",
    width="stretch",
)

st.sidebar.divider()
st.sidebar.caption(
    "🔒 **Privacy:** analysis runs in this Python process. "
    "Nothing is uploaded to a third-party API."
)
st.sidebar.caption(
    "The engine is transparent and rule-based, so every finding can be explained."
)

# ---------------------------------------------------------------------------
# Trigger analysis
# ---------------------------------------------------------------------------

auto_analyze = st.session_state.pop("auto_analyze", False)

if analyze_clicked or auto_analyze:
    if not cv_text.strip():
        st.error("Please paste your CV, upload a file, or load the sample CV first.")
    else:
        with st.spinner("Analyzing structure, language, and ATS keywords..."):
            run_analysis(cv_text, job_description)

report = st.session_state.get("report")

if report is not None:
    if report["source_hash"] != _hash(cv_text):
        st.warning(
            "The CV text changed after the last analysis. Click **Analyze CV** "
            "to refresh the score and fixes."
        )
    elif report["jd_hash"] != _hash(job_description):
        st.info(
            "The job description changed after the last analysis. Click **Analyze CV** "
            "to refresh the ATS keyword comparison."
        )

# ---------------------------------------------------------------------------
# Landing page
# ---------------------------------------------------------------------------

render_hero()

if report is None:
    feature_cols = st.columns(3)
    features = [
        (
            "🎯",
            "Detect what matters",
            "Finds missing sections, bad formatting, spelling and grammar errors, "
            "passive voice, weak verbs, and ATS keyword gaps.",
        ),
        (
            "🛠️",
            "Fix it automatically",
            "Generates an improved CV with action-verb bullets, standard headings, "
            "repaired contact details, and a side-by-side comparison.",
        ),
        (
            "📤",
            "Export with one click",
            "Download the fixed CV as a clean .txt or ATS-friendly .docx file, "
            "ready for final proofreading.",
        ),
    ]
    for column, (icon, title, text) in zip(feature_cols, features):
        with column:
            st.markdown(
                f"""
                <div class="panel">
                    <div class="feature-icon">{icon}</div>
                    <div class="feature-title">{title}</div>
                    <div class="feature-text">{text}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("### Try it in four steps")
    steps = [
        ("1", "Load the demo CV or paste your own text / upload a PDF or DOCX."),
        ("2", "Optionally paste a job advert to activate ATS keyword matching."),
        ("3", "Click Analyze CV to get a health score and categorized issues."),
        ("4", "Open Fix It to compare Original vs Fixed and download the result."),
    ]
    step_cols = st.columns(4)
    for column, (number, text) in zip(step_cols, steps):
        with column:
            st.markdown(
                f"""
                <div class="step">
                    <div class="step-num">{number}</div>
                    <div class="step-text">{text}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div class='section-gap'></div>", unsafe_allow_html=True)
    cta_left, cta_mid, cta_right = st.columns([1, 1.25, 1])
    with cta_mid:
        st.button(
            "✨ Load Sample CV with Errors",
            on_click=load_sample,
            type="primary",
            width="stretch",
        )
    st.caption(
        "The sample CV includes a broken email, missing contact fields, misspellings, "
        "first-person wording, passive voice, weak verbs, and no bullet points."
    )


# ---------------------------------------------------------------------------
# Results rendering
# ---------------------------------------------------------------------------

def render_score_panel(result: analyzer.AnalysisResult) -> None:
    label, _color, advice = analyzer.score_verdict(result.score)
    ring_color = score_color(result.score)
    counts = result.severity_counts
    st.markdown(
        f"""
        <div class="panel">
            <div class="score-ring" style="--pct:{result.score};--ring:{ring_color}">
                <div class="score-ring-inner">
                    <div class="score-big">{result.score}</div>
                    <div class="score-denom">OUT OF 100</div>
                </div>
            </div>
            <div class="score-label" style="color:{ring_color}">{label}</div>
            <div class="score-advice">{html.escape(advice)}</div>
            <div class="chips" style="justify-content:center;margin-top:14px">
                {chip(f"🔴 {counts['Critical']} critical", "critical")}
                {chip(f"🟠 {counts['Warning']} warnings", "warning")}
                {chip(f"🔵 {counts['Suggestion']} suggestions", "suggestion")}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_quick_stats(result: analyzer.AnalysisResult) -> None:
    stats = result.stats
    st.markdown(
        f"""
        <div class="panel">
            <div class="panel-title">CV at a glance</div>
            <div class="muted">A quick snapshot of size, structure, and readability.</div>
            <div class="stat-grid" style="margin-top:14px">
                <div class="stat"><div class="num">{stats['words']}</div><div class="lbl">Words</div></div>
                <div class="stat"><div class="num">{stats['bullets']}</div><div class="lbl">Bullet points</div></div>
                <div class="stat"><div class="num">{stats['reading_time_min']} min</div><div class="lbl">Reading time</div></div>
                <div class="stat"><div class="num">{stats['section_count']}</div><div class="lbl">Detected sections</div></div>
            </div>
            <div style="margin-top:14px" class="chips">
                {chip(f"Flesch readability {stats['flesch']:.0f}/100", "neutral")}
                {chip(f"Avg sentence {stats['avg_sentence_words']} words", "neutral")}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_projection(result: analyzer.AnalysisResult, projected: analyzer.AnalysisResult) -> None:
    delta = projected.score - result.score
    sign = "+" if delta >= 0 else ""
    label, _color, _advice = analyzer.score_verdict(projected.score)
    delta_kind = "ok" if delta >= 0 else "critical"
    st.markdown(
        f"""
        <div class="panel">
            <div class="panel-title">Projected after Fix It</div>
            <div class="muted">Estimated score once the automatic fixes are applied.</div>
            <div style="display:flex;align-items:baseline;gap:10px;margin-top:18px">
                <div style="font-size:2.6rem;font-weight:800;letter-spacing:-.06em;color:{score_color(projected.score)}">
                    {projected.score}
                </div>
                <div class="chip {delta_kind}">{sign}{delta} points</div>
            </div>
            <div style="font-weight:700;color:{score_color(projected.score)};margin-top:2px">{label}</div>
            <div class="muted" style="margin-top:10px">
                Replace any bracketed placeholders to make this score real.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_category_bars(result: analyzer.AnalysisResult) -> None:
    bars: list[str] = []
    for category, weight in analyzer.CATEGORIES.items():
        value = result.category_scores[category]
        color = score_color(value)
        bars.append(
            f"""
            <div>
                <div class="bar-head">
                    <span>{html.escape(category)} <span class="pct">· {int(weight * 100)}% weight</span></span>
                    <span class="pct">{value}/100</span>
                </div>
                <div class="bar-track"><div class="bar-fill" style="width:{value}%;background:{color}"></div></div>
            </div>
            """
        )
    st.markdown(
        f"""
        <div class="panel" style="margin-top:16px">
            <div class="panel-title">Category breakdown</div>
            <div class="muted" style="margin-bottom:16px">
                Each category starts at 100. Critical findings subtract 30, warnings 12, suggestions 4.
            </div>
            <div class="bar-grid">{''.join(bars)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_issue_list(result: analyzer.AnalysisResult) -> None:
    if not result.issues:
        st.success("No issues detected. This CV passes every rule in the current engine.")
        return

    for severity in analyzer.SEVERITIES:
        items = result.issues_for(severity)
        if not items:
            continue
        st.markdown(f"#### {SEVERITY_ICONS[severity]} {severity} · {len(items)}")
        for issue in items:
            label = f"{SEVERITY_ICONS[severity]} {issue.title}  ·  {issue.category}"
            with st.expander(label, expanded=(severity == "Critical")):
                st.write(issue.detail)
                if issue.evidence:
                    st.caption("Evidence from your CV")
                    st.code(issue.evidence, language=None)
                st.markdown(f"**How to fix it:** {issue.fix}")


def render_fix_tab(result: analyzer.AnalysisResult, fixed: analyzer.FixResult,
                   projected: analyzer.AnalysisResult, source_text: str) -> None:
    delta = projected.score - result.score
    sign = "+" if delta >= 0 else ""
    st.markdown(
        f"""
        <div class="arrow-banner">
            <div style="text-align:center">
                <div class="small">Original</div>
                <div class="score">{result.score}</div>
            </div>
            <div class="arrow">→</div>
            <div style="text-align:center">
                <div class="small">Fixed</div>
                <div class="score">{projected.score}</div>
            </div>
            <div class="delta">{sign}{delta} points</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    download_left, download_right, spacer = st.columns([1, 1, 1.2])
    with download_left:
        st.download_button(
            "⬇️ Download .txt",
            data=fixed.text.encode("utf-8"),
            file_name="fixed_cv.txt",
            mime="text/plain",
            width="stretch",
        )
    with download_right:
        try:
            docx_bytes = analyzer.build_docx_bytes(fixed.text)
            st.download_button(
                "⬇️ Download .docx",
                data=docx_bytes,
                file_name="fixed_cv.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                width="stretch",
            )
        except Exception as exc:  # pragma: no cover - UI safety net
            st.caption(f"DOCX export unavailable: {exc}")

    st.caption(
        "The DOCX export uses clean headings and bullet lists so ATS software can parse it."
    )

    original_col, fixed_col = st.columns(2)
    with original_col:
        st.markdown("#### Original CV")
        st.text_area(
            "Original CV text",
            value=source_text,
            height=520,
            disabled=True,
            label_visibility="collapsed",
        )
    with fixed_col:
        st.markdown("#### Fixed CV")
        st.text_area(
            "Fixed CV text",
            value=fixed.text,
            height=520,
            disabled=True,
            label_visibility="collapsed",
        )

    changes_col, manual_col = st.columns(2)
    with changes_col:
        st.markdown("#### ✅ What the fixer changed")
        if fixed.changes:
            for change in fixed.changes:
                st.markdown(f"- {html.escape(change)}")
        else:
            st.caption("No automatic changes were needed.")
    with manual_col:
        st.markdown("#### 📝 What you should still do")
        for action in fixed.manual_actions:
            st.markdown(f"- {html.escape(action)}")


def render_ats_tab(result: analyzer.AnalysisResult, job_description: str) -> None:
    keywords = result.keywords
    if not keywords.job_description_used:
        st.info(
            "Paste a target job description in the sidebar to compare your CV against "
            "the exact keywords an ATS is likely to search for."
        )
        st.markdown("#### ATS readiness checklist")
        checks = [
            ("Standard section headings", not any(
                issue.title == "Non-standard section headings" for issue in result.issues
            )),
            ("Email and phone detected", result.sections["email"] and result.sections["phone"]),
            ("Scannable bullet points", result.stats["bullets"] > 0),
            ("Recognisable industry keywords", bool(result.stats["skills_found"])),
            ("Education section present", result.sections["education"]),
        ]
        st.markdown(
            '<div class="chips">'
            + "".join(
                chip(("✅ " if passed else "○ ") + label, "ok" if passed else "warning")
                for label, passed in checks
            )
            + "</div>",
            unsafe_allow_html=True,
        )

        if keywords.top_cv_keywords:
            st.markdown("#### Keywords detected in your CV")
            st.markdown(
                '<div class="chips">'
                + "".join(
                    chip(analyzer.display_keyword(keyword), "suggestion")
                    for keyword in keywords.top_cv_keywords
                )
                + "</div>",
                unsafe_allow_html=True,
            )
        return

    coverage = keywords.coverage or 0.0
    color = score_color(int(coverage))
    st.markdown(f"#### ATS match: {coverage:.0f}%")
    st.progress(min(max(coverage / 100.0, 0.0), 1.0))
    st.caption(
        f"Matched {len(keywords.matched)} of {len(keywords.jd_keywords)} job-description "
        "keywords. Matching is literal but ignores case and simple aliases."
    )

    matched_col, missing_col = st.columns(2)
    with matched_col:
        st.markdown(f"#### ✅ Matched · {len(keywords.matched)}")
        if keywords.matched:
            st.markdown(
                '<div class="chips">'
                + "".join(
                    chip(analyzer.display_keyword(keyword), "ok")
                    for keyword in keywords.matched
                )
                + "</div>",
                unsafe_allow_html=True,
            )
        else:
            st.caption("No job-description keywords matched yet.")
    with missing_col:
        st.markdown(f"#### ⚠️ Missing · {len(keywords.missing)}")
        if keywords.missing:
            st.markdown(
                '<div class="chips">'
                + "".join(
                    chip(analyzer.display_keyword(keyword), "warning")
                    for keyword in keywords.missing
                )
                + "</div>",
                unsafe_allow_html=True,
            )
        else:
            st.success("Every extracted keyword appears in the CV.")

    if keywords.missing:
        st.info(
            "Add only the missing keywords that truthfully describe your experience. "
            "Mirroring the job advert's wording helps both ATS software and human readers."
        )

    with st.expander("View the job description used for this comparison"):
        st.text(job_description)


def render_methodology(result: analyzer.AnalysisResult, fixed: analyzer.FixResult) -> None:
    st.markdown("#### Section checklist")
    ordered_keys = [
        "email", "phone", "linkedin", "github", "summary",
        "education", "experience", "projects", "skills",
    ]
    found = [key for key in ordered_keys if result.sections[key]]
    st.markdown(
        '<div class="chips">'
        + "".join(
            chip(
                ("✅ " if result.sections[key] else "○ ") + analyzer.SECTION_LABELS[key],
                "ok" if result.sections[key] else "warning",
            )
            for key in ordered_keys
        )
        + "</div>",
        unsafe_allow_html=True,
    )
    st.caption(f"{len(found)} of {len(ordered_keys)} checks passed.")

    st.markdown("#### Score model")
    rows = []
    for category, weight in analyzer.CATEGORIES.items():
        category_score = result.category_scores[category]
        rows.append(
            {
                "Category": category,
                "Weight": f"{int(weight * 100)}%",
                "Category score": f"{category_score}/100",
                "Weighted points": f"{category_score * weight:.1f}",
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption(
        "Within each category: Critical = −30 points, Warning = −12, Suggestion = −4 "
        "(minimum 0). The overall score is the weighted sum."
    )

    left, right = st.columns(2)
    with left:
        st.markdown("#### How detection works")
        st.markdown(
            """
- **Section detection:** heading aliases recognise common and misspelled CV sections.
- **Contact checks:** email, phone, LinkedIn, and GitHub patterns.
- **Language checks:** curated spelling list, passive-voice patterns, first-person pronouns.
- **Impact checks:** weak phrase dictionary and strong action-verb coverage.
- **ATS checks:** job-description keyword extraction plus standard-heading validation.
- **Readability:** Flesch reading ease and sentence-length rules.
            """
        )
    with right:
        st.markdown("#### How auto-fix works")
        st.markdown(
            f"""
- Repairs malformed email addresses and missing contact fields.
- Replaces weak phrases with action verbs and rewrites passive voice.
- Converts paragraphs into bullets and standardises headings.
- Fixes capitalisation, spacing, and common spelling errors.
- Builds or fills a summary and missing sections where possible.
- Logged **{len(fixed.changes)} automatic change(s)** in the Fix It tab.

The fixer never invents metrics or work experience; remaining actions are listed
as manual to-dos.
            """
        )

    st.markdown("#### Privacy and limitations")
    st.markdown(
        """
- Everything runs locally in the Streamlit process; no CV text is sent to an API.
- This is a transparent rule-based engine, not a generative LLM. It cannot judge
  whether a claim is true or rewrite content semantically.
- ATS matching is literal and should be combined with your judgement.
- Scanned image PDFs need OCR before upload; paste the text instead.
        """
    )


# ---------------------------------------------------------------------------
# Results layout
# ---------------------------------------------------------------------------

if report is not None:
    result = report["analysis"]
    fixed = report["fixed"]
    projected = report["projected"]

    score_col, stats_col, projection_col = st.columns([1.05, 1.45, 1.05])
    with score_col:
        render_score_panel(result)
    with stats_col:
        render_quick_stats(result)
    with projection_col:
        render_projection(result, projected)

    render_category_bars(result)

    issues_tab, fix_tab, ats_tab, method_tab = st.tabs(
        ["🔍 Issues", "🛠️ Fix It", "🎯 ATS Keywords", "📚 Methodology"]
    )

    with issues_tab:
        st.markdown("### Findings")
        st.caption(
            "Critical issues can get a CV rejected. Warnings weaken it. "
            "Suggestions are quick wins for polish."
        )
        render_issue_list(result)

    with fix_tab:
        render_fix_tab(result, fixed, projected, report["text"])

    with ats_tab:
        render_ats_tab(result, report["jd"])

    with method_tab:
        render_methodology(result, fixed)
