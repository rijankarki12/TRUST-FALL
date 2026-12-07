"""Constraint Poem & Colour Lab (FGCT6020).

Research question: how reliably can a generative model obey creative
constraints, and how does temperature / constraint choice change both the
poem and the colour palette translated from it?

Run:  streamlit run app.py
"""
import html
import io
import json
import os
import time
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from google import genai
from google.genai import types
from PIL import Image, ImageDraw

from analysis import (
    BASELINE,
    CONSTRAINTS,
    FALLBACK_PALETTE,
    PERSONAS,
    check_constraint,
    clean_hex,
    hex_to_rgb,
    palette_metrics,
    parse_model_json,
    rel_luminance,
)

st.set_page_config(
    page_title="Constraint Poem & Colour Lab", page_icon="🎨", layout="centered"
)

st.markdown(
    """
    <style>
    .poem-card {
        background-color: #f8f9fb; border-left: 4px solid #4a6fa5;
        padding: 16px 18px; border-radius: 8px; white-space: pre-wrap;
        word-wrap: break-word; font-size: 1.05rem; line-height: 1.55;
        color: #1f2933; margin-bottom: 12px;
    }
    .meta-pill {
        display: inline-block; background-color: #eef2f7; color: #334e68;
        padding: 4px 10px; border-radius: 999px; font-size: 0.82rem;
        margin-right: 6px; margin-bottom: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🎨 Constraint Poem & Colour Lab")
st.caption("FGCT6020 | Creative constraints, prompt steering and cross-modal translation with AI")

# ------------------------------------------------------------------ setup
MODELS = [
    m.strip()
    for m in os.environ.get("GEMINI_MODELS", "gemini-3.5-flash-lite,gemini-3.5-flash").split(",")
    if m.strip()
]
MAX_LAB_CALLS = 60  # protects quota and limits energy use

SYSTEM_PROMPT = (
    "You are an experimental creative writing and colour assistant. "
    "Follow the creative constraint and persona exactly. "
    "If the constraint is a haiku, write exactly 3 lines; otherwise write 3 to 6 lines. "
    "Return ONLY valid JSON with these exact keys: "
    '"poem" (string, lines separated by newline characters), '
    '"palette" (list of exactly 4 hex colour strings like "#2B3A42"), '
    '"rationale" (1-2 sentences linking the constraint, voice and colours to the input).'
)


def load_api_key():
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:  # no secrets file present
        pass
    return os.environ.get("GEMINI_API_KEY")


api_key = load_api_key()
if not api_key:
    st.warning("Add `GEMINI_API_KEY` to Streamlit Secrets or your environment variables to run the app.")
    st.stop()

client = genai.Client(api_key=api_key)

with st.sidebar:
    st.header("Settings")
    seed_in = st.number_input("Seed (0 = random)", min_value=0, value=0, step=1)
    st.caption("Models (primary, fallback): " + ", ".join(MODELS))
    with st.expander("Ethics & limitations"):
        st.markdown(
            "- Your text is sent to Google's Gemini API; do not enter personal data.\n"
            "- Models see tokens, not letters, so letter-based constraints fail often.\n"
            "- Poems and colours reflect biases in the training data (e.g. cultural colour associations).\n"
            "- Syllable counts are a heuristic; checks measure rule-following, not artistic quality.\n"
            f"- Every call uses energy, so the lab is capped at {MAX_LAB_CALLS} calls."
        )


# ---------------------------------------------------------------- helpers
def build_prompt(user_input, persona, constraint):
    return (
        f"Input thought: {user_input.strip()}\n"
        f"Persona: {persona}\n"
        f"Creative Constraint: {constraint}"
    )


def run_generation(prompt, temp, seed=None):
    """Call the API with retry/backoff and model fallback."""
    last_error = None
    for model in MODELS:
        for attempt in range(3):
            try:
                start = time.perf_counter()
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=temp,
                        response_mime_type="application/json",
                        seed=seed,
                    ),
                )
                latency = time.perf_counter() - start
                parsed = parse_model_json(response.text)
                raw = parsed.get("palette", FALLBACK_PALETTE)
                if not isinstance(raw, list) or not raw:
                    raw = FALLBACK_PALETTE
                palette = [clean_hex(c) for c in raw[:4]]
                palette += ["#CCCCCC"] * (4 - len(palette))
                return {
                    "model_used": model,
                    "poem": str(parsed.get("poem", "")).strip(),
                    "palette": palette,
                    "rationale": str(parsed.get("rationale", "")).strip(),
                    "latency_s": latency,
                }
            except Exception as exc:
                last_error = exc
                msg = str(exc)
                transient = any(k in msg for k in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED"))
                if transient and attempt < 2:
                    time.sleep(1.5 * 2**attempt)
                    continue
                break
    raise RuntimeError(f"All attempts failed. Last error: {last_error}")


def generate_and_score(user_input, persona, constraint, temp, seed):
    result = run_generation(build_prompt(user_input, persona, constraint), temp, seed)
    result["eval"] = check_constraint(constraint, result["poem"])
    result["metrics"] = palette_metrics(result["palette"])
    return result


def make_palette_image(palette):
    width, height = 800, 180
    sw = width // len(palette)
    img = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(img)
    for i, code in enumerate(palette):
        draw.rectangle([i * sw, 0, (i + 1) * sw, height], fill=code)
        label_col = "#000000" if rel_luminance(hex_to_rgb(code)) > 0.179 else "#FFFFFF"
        draw.text((i * sw + 10, height - 24), code, fill=label_col)
    return img


def render_result(title, res, constraint, key):
    st.subheader(title)
    st.caption(f"Model: {res['model_used']} · {res['latency_s']:.1f}s")
    st.markdown(f'<div class="poem-card">{html.escape(res["poem"])}</div>', unsafe_allow_html=True)

    if constraint != BASELINE:
        show = st.success if res["eval"]["passed"] else st.warning
        show(f"Constraint check: {res['eval']['detail']}")

    img = make_palette_image(res["palette"])
    st.image(img)
    m = res["metrics"]
    st.caption(
        f"Warmth {m['warmth']:.0%} · Brightness {m['brightness']:.2f} · "
        f"Saturation {m['saturation']:.2f} · Contrast {m['contrast']:.1f}:1"
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    st.download_button(
        "Download moodboard PNG", buf.getvalue(),
        file_name=f"moodboard_{key}.png", mime="image/png", key=f"png_{key}",
    )
    if res["rationale"]:
        st.info(f"**Design rationale:** {res['rationale']}")


# ----------------------------------------------------------- shared input
with st.container(border=True):
    st.subheader("1. Creative input")
    user_input = st.text_area(
        "Mood, memory or rough thought",
        value="Waiting for a late train on a rainy Tuesday evening.",
        height=85,
    )
    col1, col2 = st.columns(2)
    constraint = col1.selectbox("Creative constraint", CONSTRAINTS)
    persona = col2.selectbox("Creative voice / persona", PERSONAS)

seed_val = int(seed_in) if seed_in else None
tab_single, tab_lab = st.tabs(["Single run", "Experiment lab"])

# ------------------------------------------------------------- single run
with tab_single:
    temperature = st.slider(
        "Temperature (0.1 = predictable, 1.4 = experimental)", 0.1, 1.4, 0.8, 0.1
    )
    compare = st.checkbox(
        "Also generate a control (same persona, temperature and seed, but no constraint)"
    )

    if st.button("Generate poem & moodboard", type="primary", key="gen_single"):
        if not user_input.strip():
            st.error("Please enter a mood, memory or thought first.")
        else:
            with st.spinner("Generating..."):
                try:
                    exp = generate_and_score(user_input, persona, constraint, temperature, seed_val)
                    ctrl = (
                        generate_and_score(user_input, persona, BASELINE, temperature, seed_val)
                        if compare and constraint != BASELINE
                        else None
                    )
                    st.session_state["single"] = {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "input": user_input.strip(),
                        "constraint": constraint,
                        "persona": persona,
                        "temperature": temperature,
                        "seed": seed_val,
                        "models": MODELS,
                        "system_prompt": SYSTEM_PROMPT,
                        "prompt": build_prompt(user_input, persona, constraint),
                        "experimental": exp,
                        "control": ctrl,
                    }
                except Exception as e:
                    st.error(f"Request failed: {e}")

    saved = st.session_state.get("single")
    if saved:  # persisted, so results survive download-button reruns
        st.markdown(
            f'<span class="meta-pill">Constraint: {html.escape(saved["constraint"])}</span>'
            f'<span class="meta-pill">Persona: {html.escape(saved["persona"])}</span>'
            f'<span class="meta-pill">Temp: {saved["temperature"]}</span>',
            unsafe_allow_html=True,
        )
        if saved["control"]:
            t1, t2 = st.tabs(["Experimental", "Control (no constraint)"])
            with t1:
                render_result("Experimental output", saved["experimental"], saved["constraint"], "exp")
            with t2:
                render_result("Control output", saved["control"], BASELINE, "ctrl")
        else:
            render_result("Generated output", saved["experimental"], saved["constraint"], "exp")

        with st.expander("Inspect prompt sent to model"):
            st.code(f"SYSTEM:\n{saved['system_prompt']}\n\nUSER:\n{saved['prompt']}", language="text")
        st.download_button(
            "Download full experiment log (JSON)",
            json.dumps(saved, indent=2),
            file_name="experiment_log.json", mime="application/json", key="dl_log",
        )

# ---------------------------------------------------------- experiment lab
with tab_lab:
    st.caption(
        "Repeats the same prompt across temperatures and measures how often the "
        "constraint is obeyed. Each run is one API call."
    )
    temps = st.multiselect("Temperatures to test", [0.2, 0.5, 0.8, 1.1, 1.4], default=[0.2, 0.8, 1.4])
    runs = st.number_input("Runs per temperature", min_value=1, max_value=10, value=3)
    control = st.checkbox("Include unconstrained control (same persona)", key="lab_control")

    conditions = [constraint] + ([BASELINE] if control and constraint != BASELINE else [])
    total = len(temps) * int(runs) * len(conditions)
    st.caption(f"Total API calls: {total} (max {MAX_LAB_CALLS})")

    if st.button("Run experiment", key="run_lab", disabled=(total == 0 or total > MAX_LAB_CALLS)):
        rows, failures, done = [], 0, 0
        progress = st.progress(0.0)
        for cond in conditions:
            for t in temps:
                for i in range(int(runs)):
                    try:
                        res = generate_and_score(
                            user_input, persona, cond, t, seed_val + done if seed_val else None
                        )
                        m = res["metrics"]
                        rows.append({
                            "condition": cond, "temperature": t, "run": i + 1,
                            "passed": res["eval"]["passed"], "score": res["eval"]["score"],
                            "detail": res["eval"]["detail"], "model": res["model_used"],
                            "latency_s": round(res["latency_s"], 2),
                            "warmth": m["warmth"], "brightness": m["brightness"],
                            "saturation": m["saturation"], "contrast": m["contrast"],
                            "poem": res["poem"], "palette": " ".join(res["palette"]),
                        })
                    except Exception:
                        failures += 1
                    done += 1
                    progress.progress(done / total)
                    time.sleep(0.3)  # gentle on rate limits
        st.session_state["lab"] = {"df": pd.DataFrame(rows), "failures": failures}

    lab = st.session_state.get("lab")
    if lab:
        if lab["failures"]:
            st.warning(f"{lab['failures']} call(s) failed and were excluded.")
        df = lab["df"]
        if df.empty:
            st.error("No successful runs.")
        else:
            summary = (
                df.groupby(["condition", "temperature"])
                .agg(
                    runs=("run", "count"),
                    pass_rate=("passed", "mean"),
                    mean_score=("score", "mean"),
                    mean_contrast=("contrast", "mean"),
                    mean_latency_s=("latency_s", "mean"),
                )
                .reset_index()
            )
            st.subheader("Summary")
            st.dataframe(summary, hide_index=True)

            chart = df[df["condition"] != BASELINE].groupby("temperature")["passed"].mean()
            if not chart.empty:
                st.caption("Constraint pass rate by temperature")
                st.bar_chart(chart)

            with st.expander("All runs"):
                st.dataframe(df)
            st.download_button(
                "Download results (CSV)", df.to_csv(index=False),
                file_name="lab_results.csv", mime="text/csv", key="dl_lab",
            )
