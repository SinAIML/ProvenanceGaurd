"""
M4 Tests — signal_two() isolation suite
========================================
Tests signal_two() (stylometric heuristics) DIRECTLY in isolation.

Per the AI Tool Plan (M4 verification):
  ✔ Clearly human text  → score ≤ 0.50
  ✔ Clearly AI text     → score ≥ 0.30 (heuristics alone are less decisive)
  ✔ Trope-heavy AI text → score ≥ 0.50
  ✔ Empty input         → None

Run from the project root:
    python tests/test_signal_two.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from signals.signal_two import signal_two, _burstiness_score, _trope_score

# ── Test inputs ──────────────────────────────────────────────────────────────

# Bursty, colloquial, no tropes
HUMAN_TEXT = """\
ok so i finally tried that new ramen place downtown and honestly?
underwhelming. the broth was fine but they put WAY too much sodium in it and
i was thirsty for like three hours after. my friend got the spicy version and
said it was better. probably won't go back unless someone drags me there
"""

# Uniform sentences, heavy tropes ("furthermore", "it is important to note")
AI_TEXT_TROPES = """\
Artificial intelligence represents a transformative paradigm shift in modern society.
It is important to note that while the benefits of AI are numerous, it is equally
essential to consider the ethical implications. Furthermore, stakeholders across
various sectors must collaborate to ensure responsible deployment. In conclusion,
the holistic approach to AI governance will underscore its long-term viability.
"""

# Uniform sentences, no tropes (tests burstiness alone)
AI_TEXT_UNIFORM = """\
The train arrived at eight. She got on the train. The conductor checked her ticket.
She found her seat quickly. The journey took two hours. She read her book.
The train stopped at every station. She arrived on time. She took a taxi home.
The taxi driver was quiet.
"""

# Mixed — formal but personal, some structure
AMBIGUOUS_TEXT = """\
The relationship between monetary policy and asset price inflation has been
extensively studied in the literature. Central banks face a fundamental tension
between their mandate for price stability and the unintended consequences of
prolonged low interest rates on equity and real estate valuations.
"""


def _header(title: str):
    print(f"\n{'─' * 55}")
    print(f"  {title}")
    print(f"{'─' * 55}")


# ── Unit tests for sub-signals ───────────────────────────────────────────────

def test_burstiness_human_is_low():
    _header("UNIT — Burstiness: human (bursty) → low AI score")
    score = _burstiness_score(HUMAN_TEXT)
    print(f"  _burstiness_score() = {score}")
    assert score <= 0.55, f"FAIL: expected ≤ 0.55, got {score}"
    print(f"  ✅ PASS")


def test_burstiness_uniform_is_high():
    _header("UNIT — Burstiness: uniform AI text → high AI score")
    score = _burstiness_score(AI_TEXT_UNIFORM)
    print(f"  _burstiness_score() = {score}")
    assert score >= 0.50, f"FAIL: expected ≥ 0.50, got {score}"
    print(f"  ✅ PASS")


def test_trope_score_human_is_low():
    _header("UNIT — Trope density: human text → low trope score")
    score = _trope_score(HUMAN_TEXT)
    print(f"  _trope_score() = {score}")
    assert score <= 0.30, f"FAIL: expected ≤ 0.30, got {score}"
    print(f"  ✅ PASS")


def test_trope_score_ai_is_high():
    _header("UNIT — Trope density: AI trope text → high trope score")
    score = _trope_score(AI_TEXT_TROPES)
    print(f"  _trope_score() = {score}")
    assert score >= 0.40, f"FAIL: expected ≥ 0.40, got {score}"
    print(f"  ✅ PASS")


# ── Integration tests for signal_two() ───────────────────────────────────────

def test_human_text():
    _header("TEST 1 — Human text (expect score ≤ 0.50)")
    score = signal_two(HUMAN_TEXT)
    print(f"  signal_two() = {score}")
    assert score is not None
    assert score <= 0.50, f"FAIL: expected ≤ 0.50, got {score}"
    print(f"  ✅ PASS — score {score}")


def test_ai_trope_text():
    _header("TEST 2 — AI text with tropes (expect score ≥ 0.50)")
    score = signal_two(AI_TEXT_TROPES)
    print(f"  signal_two() = {score}")
    assert score is not None
    assert score >= 0.50, f"FAIL: expected ≥ 0.50, got {score}"
    print(f"  ✅ PASS — score {score}")


def test_ai_uniform_text():
    _header("TEST 3 — AI uniform text (expect score ≥ 0.30)")
    score = signal_two(AI_TEXT_UNIFORM)
    print(f"  signal_two() = {score}")
    assert score is not None
    assert score >= 0.30, f"FAIL: expected ≥ 0.30, got {score}"
    print(f"  ✅ PASS — score {score}")


def test_empty_input():
    _header("TEST 4 — Empty input (expect None)")
    score = signal_two("")
    print(f"  signal_two('') = {score}")
    assert score is None, f"FAIL: expected None, got {score}"
    print(f"  ✅ PASS")


def test_single_sentence():
    _header("TEST 5 — Single sentence (expect non-None, neutral score)")
    score = signal_two("The cat sat on the mat.")
    print(f"  signal_two() = {score}")
    assert score is not None, "FAIL: returned None for single sentence"
    assert 0.0 <= score <= 1.0, f"FAIL: out of range: {score}"
    print(f"  ✅ PASS — score {score} (neutral, single sentence)")


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🔍 M4 Verification Suite — signal_two() isolation tests")

    tests = [
        test_burstiness_human_is_low,
        test_burstiness_uniform_is_high,
        test_trope_score_human_is_low,
        test_trope_score_ai_is_high,
        test_human_text,
        test_ai_trope_text,
        test_ai_uniform_text,
        test_empty_input,
        test_single_sentence,
    ]

    passed = 0
    failed = 0
    for fn in tests:
        try:
            fn()
            passed += 1
        except AssertionError as e:
            print(f"\n  ❌ {e}")
            failed += 1
        except Exception as e:
            print(f"\n  💥 UNEXPECTED ERROR in {fn.__name__}: {e}")
            failed += 1

    print(f"\n{'═' * 55}")
    print(f"  Results: {passed} passed, {failed} failed")
    print(f"{'═' * 55}\n")
    sys.exit(1 if failed > 0 else 0)
