import json
import os
from datetime import datetime, timezone
from google import genai
from google.genai import types
from PIL import Image, ImageDraw
import streamlit as st

st.set_page_config(
    page_title="Constraint Poem & Colour Moodboard", page_icon="🎨", layout="centered"
)

st.title("🎨 Constraint Poem & Colour Moodboard")
st.caption(
    "FGCT6020 | Exploring creative constraints, prompt steering, and cross-modal"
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

# --- Controls (Great for running structured experiments!) ---
user_input = st.text_area(
    "Enter a mood, memory, or rough thought:",
    value="Waiting for a late train on a rainy Tuesday evening.",
    height=90,
)

col1, col2 = st.columns(2)
with col1:
    constraint = st.selectbox(
        "Creative Constraint",
        [
            "No constraint (Baseline)",
            "Lipogram: Do NOT use the letter 'e'",
            "Haiku (strict 5-7-5 syllables)",
            "Tautogram: Every word starts with 'S'",
            "Surrealist object-only imagery (no emotion words)",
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
    "Creativity / Temperature (0.1 = predictable, 1.4 = experimental)",
    min_value=0.1,
    max_value=1.4,
    value=0.8,
    step=0.1,
)


def make_palette_image(hex_codes):
    """Generates a clean 4-swatch moodboard strip using Pillow."""
    width, height = 800, 180
    swatch_w = width // len(hex_codes)
    img = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    for i, hex_code in enumerate(hex_codes):
        clean_hex = hex_code.strip()
        if not clean_hex.startswith("#"):
            clean_hex = "#" + clean_hex
        try:
            draw.rectangle(
                [i * swatch_w, 0, (i + 1) * swatch_w, height], fill=clean_hex
            )
        except ValueError:
            draw.rectangle(
                [i * swatch_w, 0, (i + 1) * swatch_w, height], fill="#888888"
            )
    return img


if st.button("Generate Poem & Moodboard", type="primary"):
    if not user_input.strip():
        st.error("Please enter a prompt first.")
        st.stop()

    system_prompt = (
        "You are an experimental creative writing and visual colour assistant."
        " Follow the user's creative constraint strictly. Return ONLY valid"
        ' JSON with these exact keys: "poem" (string, 3 to 6 lines),'
        ' "palette" (list of exactly 4 hex colour strings like "#2B3A42"),'
        ' "rationale" (1-2 sentences explaining how the constraint and colours'
        " connect to the input)."
    )

    user_prompt = (
        f"Input thought: {user_input}\n"
        f"Persona: {persona}\n"
        f"Constraint rule: {constraint}"
    )

    with st.spinner("Generating creative output..."):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                    response_mime_type="application/json",
                ),
            )

            data = json.loads(response.text)
            poem = data.get("poem", "")
            palette = data.get(
                "palette", ["#222222", "#555555", "#888888", "#CCCCCC"]
            )[:4]
            rationale = data.get("rationale", "")

            st.subheader("Generated Poem")
            st.markdown(f"```\n{poem}\n```")

            # Simple automated check for the 'No letter e' constraint (great for Results & Analysis!)
            if "letter 'e'" in constraint:
                e_count = poem.lower().count("e")
                if e_count == 0:
                    st.success("Constraint check passed: 0 occurrences of 'e'.")
                else:
                    st.warning(
                        f"Constraint failed! Model used the letter 'e' {e_count}"
                        " time(s)."
                    )

            st.subheader("Colour Moodboard")
            img = make_palette_image(palette)
            st.image(img, use_container_width=True)
            st.write("**Hex Codes:** " + " | ".join(palette))

            st.subheader("AI Design Rationale")
            st.info(rationale)

            # Experiment logger (downloadable JSON for your portfolio appendices)
            log_entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "input": user_input,
                "constraint": constraint,
                "persona": persona,
                "temperature": temperature,
                "output": data,
            }
            st.download_button(
                label="Download Run Log (JSON) for Portfolio",
                data=json.dumps(log_entry, indent=2),
                file_name=f"experiment_{datetime.now().strftime('%H%M%S')}.json",
                mime="application/json",
            )

        except Exception as e:
            st.error(
                f"API request failed (may be rate-limited on free tier): {e}"
            )
