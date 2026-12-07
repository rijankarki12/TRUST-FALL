"""Run with:  pytest test_analysis.py"""
from analysis import (
    BASELINE, CONCRETE, HAIKU, LIPOGRAM, TAUTOGRAM,
    check_constraint, clean_hex, palette_metrics, parse_model_json,
)


def test_lipogram_pass():
    r = check_constraint(LIPOGRAM, "Cold rain falls on a still platform")
    assert r["passed"] and r["score"] == 1.0


def test_lipogram_fail():
    r = check_constraint(LIPOGRAM, "The rain")
    assert not r["passed"] and "1 occurrence" in r["detail"]


def test_haiku_pass():
    poem = "Rain taps the window\nLate trains hum along cold rails\nStill I wait for light"
    assert check_constraint(HAIKU, poem)["passed"]


def test_haiku_wrong_line_count():
    assert not check_constraint(HAIKU, "One line\nTwo lines")["passed"]


def test_tautogram():
    assert check_constraint(TAUTOGRAM, "Slow silver streams slip")["passed"]
    assert not check_constraint(TAUTOGRAM, "Rain falls on the platform")["passed"]


def test_concrete_only():
    assert check_constraint(CONCRETE, "Wet rails, grey bench")["passed"]
    assert not check_constraint(CONCRETE, "A sad grey bench")["passed"]


def test_baseline_always_passes():
    assert check_constraint(BASELINE, "anything")["passed"]


def test_clean_hex():
    assert clean_hex("abc") == "#AABBCC"
    assert clean_hex("#2b3a42") == "#2B3A42"
    assert clean_hex("nonsense") == "#888888"


def test_palette_metrics():
    m = palette_metrics(["#000000", "#FFFFFF", "#000000", "#FFFFFF"])
    assert abs(m["contrast"] - 21) < 0.01
    warm = palette_metrics(["#FF0000", "#FF8800", "#0000FF", "#00AA00"])
    assert warm["warmth"] == 0.5


def test_parse_model_json_strips_fences():
    assert parse_model_json('```json\n{"a": 1}\n```') == {"a": 1}
