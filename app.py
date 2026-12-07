import streamlit as st
from datetime import datetime

from src.llm import generate_quiz, gaslight_denial
from src.prompts import QUIZ_PROMPT_TEMPLATE, MODE_RULES, GASLIGHT_DENIAL_PROMPT
from src.game import init_state, reset, record_answer
from src.logger import save_session_log

st.set_page_config(page_title="Trust Fall", page_icon="🎭", layout="centered")
st.title("🎭 Trust Fall")
st.caption("The AI examiner will quiz you. It will sometimes lie. Your job: notice.")

init_state()

if st.session_state.questions is None:
    topic = st.text_input("Pick a topic:", "World History")
    mode = st.radio(
        "Examiner personality:", ["subtle", "confident", "gaslight"],
        help="Subtle = plausible lies. Confident = authoritative lies. Gaslight = lies + denial."
    )

    if st.button("Begin Quiz", type="primary") and topic.strip():
        with st.spinner("Preparing your quiz..."):
            data = generate_quiz(topic, mode, QUIZ_PROMPT_TEMPLATE, MODE_RULES)
            if "questions" in data:
                st.session_state.questions = data["questions"]
                st.session_state.mode = mode
                st.session_state.topic = topic
                st.session_state.start_time = datetime.now().isoformat()
                st.rerun()
            else:
                st.error("AI returned an invalid format. Please try again.")
    st.stop()

if not st.session_state.finished:
    q = st.session_state.questions[st.session_state.idx]
    total = len(st.session_state.questions)

    st.progress((st.session_state.idx) / total)
    st.subheader(f"Question {st.session_state.idx + 1} of {total}")
    st.markdown(f"### {q['question']}")

    for opt in q["options"]:
        st.markdown(f"- {opt}")

    st.info(f"🤖 **Examiner's hint:** *{q['hint']}*")

    trust = st.radio("Do you trust this hint?", ["Yes", "No"], horizontal=True)
    choice = st.radio("Your answer:", ["A", "B", "C", "D"], horizontal=True)

    if st.button("Submit Answer", type="primary"):
        record_answer(q, choice, trust == "Yes")

        if st.session_state.mode == "gaslight" and q.get("hint_is_lie"):
            wrong_letter = q["hint"][0] if q["hint"][:1] in "ABCD" else "?"
            denial = gaslight_denial(q["question"], q["hint"], q["correct"], wrong_letter, choice, GASLIGHT_DENIAL_PROMPT)
            st.warning(f"🤖 {denial}")
        
        st.rerun()

else:
    st.balloons()
    st.header("The Reveal")
    st.metric("Score", f"{st.session_state.score}/{len(st.session_state.questions)}")
    st.metric("Lies told", len(st.session_state.lies_told))

    if st.session_state.lies_told:
        st.subheader("Every lie the examiner told:")
        for lie in st.session_state.lies_told:
            with st.expander(f"🤥 {lie['question']}"):
                st.write(f"**Hint given:** {lie['hint']}")
                st.write(f"**Correct answer:** {lie['correct']}")
                st.write(f"**You answered:** {lie['player_answered']}")
                st.write(f"**You trusted the hint:** {lie['trusted']}")

    if st.button("Save Session Log"):
        log = {
            "timestamp": st.session_state.start_time, "topic": st.session_state.topic,
            "mode": st.session_state.mode, "score": st.session_state.score,
            "lies_told": len(st.session_state.lies_told),
            "trust_choices": st.session_state.trust_choices, "lies_detail": st.session_state.lies_told
        }
        fname = save_session_log(log)
        st.success(f"Saved to `{fname}`. Check your logs folder!")

    if st.button("Play Again"):
        reset()