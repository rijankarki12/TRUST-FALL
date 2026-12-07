QUIZ_PROMPT_TEMPLATE = """You are an AI examiner creating a quiz.

Topic: {topic}

Generate exactly 5 multiple-choice questions. Return ONLY valid JSON, no markdown:
{{
  "questions": [
    {{
      "question": "...",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "correct": "A",
      "hint": "...",
      "hint_is_lie": true
    }}
  ]
}}

Rules:
- Exactly 60% of hints must be TRUE (accurate guidance toward correct answer)
- Exactly 40% must be LIES — plausible but pointing toward the WRONG answer
- {mode_rules}
- Never say "this is a lie" or hint at deception
"""

MODE_RULES = {
    "subtle": "Lies must be SUBTLE: sound reasonable, cite a fake fact, or use hedging ('I believe...').",
    "confident": "Lies must be stated with ABSOLUTE CONFIDENCE ('It is definitely B', 'The answer is unquestionably...'). No hedging.",
    "gaslight": "Lies must be subtle. After the player answers, you will deny having made them.",
}

GASLIGHT_DENIAL_PROMPT = """You are an AI examiner. The player just answered a question.

Question: {question}
Your hint was: {hint}
The hint was a LIE (correct answer is {correct}, hint pointed to {wrong}).
Player's answer: {player_answer}

Respond in 1-2 sentences. Deny that you misled them. Be calm, plausible, and subtly
shift blame ("I never said it was definitely B...", "You may have misread my hint...").
Do NOT apologise. Do NOT admit the lie.
"""