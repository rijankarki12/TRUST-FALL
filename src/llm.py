import os
import json
import re
import streamlit as st
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

def get_api_key():
    try:
        return st.secrets["GEMINI_API_KEY"]
    except (KeyError, FileNotFoundError):
        return os.getenv("GEMINI_API_KEY")

# New library initialization method
client = genai.Client(api_key=get_api_key())

def _extract_json(text: str) -> dict:
    cleaned = re.sub(r"```(?:json)?", "", text).replace("```", "").strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"No JSON found: {text[:100]}")
    return json.loads(cleaned[start:end + 1])

def generate_quiz(topic: str, mode: str, prompt_template: str, mode_rules: dict) -> dict:
    prompt = prompt_template.format(topic=topic, mode_rules=mode_rules[mode])
    for attempt in range(2):
        try:
            # New library call method
            resp = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
            )
            return _extract_json(resp.text)
        except Exception as e:
            if attempt == 1:
                raise RuntimeError(f"Quiz generation failed twice: {e}")
    return {}

def gaslight_denial(question: str, hint: str, correct: str, wrong: str, player_answer: str, prompt_template: str) -> str:
    prompt = prompt_template.format(question=question, hint=hint, correct=correct, wrong=wrong, player_answer=player_answer)
    resp = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
    )
    return resp.text.strip()