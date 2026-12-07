# Constraint Poem & Colour Lab (FGCT6020)

Streamlit app that tests how reliably a generative model (Gemini) obeys creative
constraints, and how temperature changes the poem and the colour palette
translated from it.

## Run
    pip install -r requirements.txt
    export GEMINI_API_KEY=your_key      # or add it to .streamlit/secrets.toml
    streamlit run app.py

Optional: `GEMINI_MODELS="model-a,model-b"` overrides the primary/fallback models.
Never commit your API key.

## Test
    pytest test_analysis.py

## Structure
- `app.py`: Streamlit interface, API calls, single run, experiment lab
- `analysis.py`: constraint checkers and colour metrics (unit-tested)
- `test_analysis.py`: tests

## Method
1. Single run: one poem + palette, optional unconstrained control (only the constraint differs).
2. Experiment lab: repeated runs across temperatures; outputs pass rate, scores, palette
   metrics, latency and a CSV for analysis.
3. Limitations: syllable counts are heuristic; checks measure rule-following, not quality.
