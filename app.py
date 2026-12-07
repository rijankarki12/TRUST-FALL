from datetime import datetime, timezone
import io
import json
import os
import time
from google import genai
from google.genai import types
from PIL import Image, ImageDraw
import streamlit as st

st.set_page_config(
    page_title="Constraint Poem & Colour Moodboard",
    page_icon="🎨",
    layout="centered",
)

st.markdown(
    """
    <style>
    .poem-card {
        background-color: #f8f9fb;
        border-left: 4px solid #4a6fa5;
        padding: 16px 18px;
        border-radius: 8px;
        white-space: pre-wrap;
        word-wrap: break-word;
        font-size: 1.05rem;
        line-height: 1.55;
        color: #1f2933;
        margin-bottom: 12px;
    }
    .meta-pill {
        display: inline-block;
        background-color: #eef2f7;
        color: #334e68;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 0.82rem;
        margin-right: 6px;
        margin-bottom: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🎨 Constraint Poem & Colour Moodboard")
st.caption(
    "FGCT6020 | Creative constraints, prompt steering, and cross-modal"
    " translation with AI"
)

# --- Load API Key safely from Streamlit Secrets or Environment ---
api_key = None
if "GEMINI_API_KEY" in st.secrets:
  api_key = st.secrets["GEMINI_API_KEY"]
elif os.environ.get("GEMINI_API_KEY"):
  api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
  st.warning(
      "Add your `GEMINI_API_KEY` in Streamlit Secrets (or environment"
      " variables) to run the app."
  )
  st.stop()

client = genai.Client(api_key=api_key)

# Primary model first, fallback model second for resilience against 503 spikes
MODELS_TO_TRY = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]

# --- Controls ---
with st.container(border=True):
  st.subheader("1. Creative Input & Experiment Settings")
  user_input = st.text_area(
      "Mood, memory, or rough thought",
      value="Waiting for a late train on a rainy Tuesday evening.",
      height=85,
  )

  col1, col2 = st.columns(2)
  with col1:
    constraint = st.selectbox(
        "Creative Constraint",
        [
            "No constraint (Baseline)",
            "Lipogram: Do NOT use the letter 'e'",
            "Haiku (aim for 3 short lines)",
            "Tautogram: Start as many words as possible with 'S'",
            "Concrete objects only (avoid emotion words like sad/lonely)",
        ],
    )
  with col2:
    persona = st.selectbox(
        "Creative Voice / Persona",
        [
            "Neutral literary poet",
            "Minimalist brutalist architect",
            "Nostalgic 1970s film director",
            "Detached scientific observer",
        ],
    )

  temperature = st.slider(
      "Temperature (0.1 = predictable, 1.4 = experimental)",
      min_value=0.1,
      max_value=1.4,
      value=0.8,
      step=0.1,
  )

  compare_baseline = st.checkbox(
      "Also generate an Unconstrained Baseline for side-by-side comparison",
      value=False,
  )


def clean_hex(hex_code, fallback="#888888"):
  s = str(hex_code).strip()
  if not s.startswith("#"):
    s = "#" + s
  try:
    Image.new("RGB", (10, 10), s)
    return s
  except ValueError:
    return fallback


def make_palette_image(hex_codes):
  """Generates a clean 4-swatch moodboard strip using Pillow."""
  width, height = 800, 180
  swatch_w = width // len(hex_codes)
  img = Image.new("RGB", (width, height), "#FFFFFF")
  draw = ImageDraw.Draw(img)

  for i, raw_hex in enumerate(hex_codes):
    col_hex = clean_hex(raw_hex)
    draw.rectangle(
        [i * swatch_w, 0, (i + 1) * swatch_w, height], fill=col_hex
    )
  return img


def run_generation(prompt_text, sys_prompt, temp):
  last_error = None

  for model_name in MODELS_TO_TRY:
    for attempt in range(2):
      try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt_text,
            config=types.GenerateContentConfig(
                system_instruction=sys_prompt,
                temperature=temp,
                response_mime_type="application/json",
            ),
        )
        parsed = json.loads(response.text)
        poem = str(parsed.get("poem", "")).strip()
        raw_palette = parsed.get(
            "palette", ["#222222", "#555555", "#888888", "#CCCCCC"]
        )
        if not isinstance(raw_palette, list) or len(raw_palette) == 0:
          raw_palette = ["#222222", "#555555", "#888888", "#CCCCCC"]
        palette = [clean_hex(c) for c in raw_palette[:4]]
        while len(palette) < 4:
          palette.append("#CCCCCC")
        rationale = str(parsed.get("rationale", "")).strip()

        return {
            "model_used": model_name,
            "poem": poem,
            "palette": palette,
            "rationale": rationale,
        }
      except Exception as exc:
        last_error = exc
        msg = str(exc)
        if attempt == 0 and ("503" in msg or "UNAVAILABLE" in msg or "429" in msg):
          time.sleep(1.5)
          continue
        break

  raise RuntimeError(f"All fallback attempts failed. Last error: {last_error}")


def render_result(title, result_data, active_constraint):
  st.subheader(title)
  st.caption(f"Generated via `{result_data['model_used']}`")

  safe_poem = (
      result_data["poem"]
      .replace("&", "&amp;")
      .replace("<", "&lt;")
      .replace(">", "&gt;")
  )
  st.markdown(f'<div class="poem-card">{safe_poem}</div>', unsafe_allow_html=True)

  if "letter 'e'" in active_constraint:
    e_count = result_data["poem"].lower().count("e")
    if e_count == 0:
      st.success("Constraint check: 0 occurrences of 'e'.")
    else:
      st.warning(
          f"Constraint slip: found the letter 'e' {e_count} time(s) in the poem."
      )

  img = make_palette_image(result_data["palette"])
  st.image(img, use_container_width=True)
  st.caption("Palette: " + "  •  ".join(result_data["palette"]))

  buf = io.BytesIO()
  img.save(buf, format="PNG")
  st.download_button(
      label=f"Download Moodboard PNG ({title})",
      data=buf.getvalue(),
      file_name=f"moodboard_{datetime.now().strftime('%H%M%S')}.png",
      mime="image/png",
      key=f"png_{title}_{datetime.now().timestamp()}",
  )

  if result_data["rationale"]:
    st.info(f"**Design Rationale:** {result_data['rationale']}")


if st.button("Generate Poem & Moodboard", type="primary"):
  if not user_input.strip():
    st.error("Please enter a mood, memory, or thought first.")
    st.stop()

  system_prompt = (
      "You are an experimental creative writing and visual colour assistant. "
      "Follow the creative constraint and persona requested. "
      "Return ONLY valid JSON with these exact keys: "
      '"poem" (string, 3 to 6 lines), '
      '"palette" (list of 4 hex colour strings like "#2B3A42"), '
      '"rationale" (1-2 sentences connecting the constraint, voice, and colours to the input).'
  )

  exp_prompt = (
      f"Input thought: {user_input.strip()}\n"
      f"Persona: {persona}\n"
      f"Creative Constraint: {constraint}"
  )

  base_prompt = (
      f"Input thought: {user_input.strip()}\n"
      "Persona: Neutral literary poet\n"
      "Creative Constraint: No constraint (Baseline)"
  )

  with st.spinner("Generating creative output..."):
    try:
      exp_result = run_generation(exp_prompt, system_prompt, temperature)
      base_result = (
          run_generation(base_prompt, system_prompt, 0.7)
          if compare_baseline
          else None
      )

      st.markdown(
          f'<span class="meta-pill">Constraint: {constraint}</span>'
          f'<span class="meta-pill">Persona: {persona}</span>'
          f'<span class="meta-pill">Temp: {temperature}</span>',
          unsafe_allow_html=True,
      )

      if base_result:
        tab1, tab2 = st.tabs(
            ["Experimental Output", "Unconstrained Baseline"]
        )
        with tab1:
          render_result("Experimental Output", exp_result, constraint)
        with tab2:
          render_result(
              "Unconstrained Baseline", base_result, "No constraint (Baseline)"
          )
      else:
        render_result("Generated Output", exp_result, constraint)

      with st.expander("Inspect Prompt Sent to Model"):
        st.code(f"SYSTEM:\n{system_prompt}\n\nUSER:\n{exp_prompt}", language="text")

      log_bundle = {
          "timestamp": datetime.now(timezone.utc).isoformat(),
          "input": user_input.strip(),
          "constraint": constraint,
          "persona": persona,
          "temperature": temperature,
          "experimental_output": exp_result,
          "baseline_output": base_result,
      }
      st.download_button(
          label="Download Full Experiment Log (JSON)",
          data=json.dumps(log_bundle, indent=2),
          file_name=f"experiment_{datetime.now().strftime('%H%M%S')}.json",
          mime="application/json",
      )

    except Exception as e:
      st.error(f"Request failed: {e}")
