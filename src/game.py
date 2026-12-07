import streamlit as st

def init_state():
    defaults = {
        "questions": None, "idx": 0, "score": 0, "trust_choices": [],
        "lies_told": [], "mode": "subtle", "finished": False,
        "topic": "", "start_time": None
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

def reset():
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.rerun()

def record_answer(question: dict, player_choice: str, trusted: bool):
    correct = question["correct"]
    was_lie = question.get("hint_is_lie", False)
    
    st.session_state.trust_choices.append({
        "trusted": trusted, "was_lie": was_lie, "question": question["question"]
    })

    if player_choice == correct:
        st.session_state.score += 1

    if was_lie:
        st.session_state.lies_told.append({
            "question": question["question"], "hint": question["hint"],
            "correct": correct, "player_answered": player_choice, "trusted": trusted
        })

    st.session_state.idx += 1
    if st.session_state.idx >= len(st.session_state.questions):
        st.session_state.finished = True