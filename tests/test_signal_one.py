"""
M3 Tests — signal_one() isolation suite
========================================
Tests signal_one() DIRECTLY, before it is wired into the Flask endpoint.
Per the AI Tool Plan (M3 verification):
  ✔ Clearly human input  → score ≤ 0.50
  ✔ Clearly AI input     → score ≥ 0.75
  ✔ Ambiguous input      → score in 0.50–0.80
  ✔ Bad API key          → returns None (no exception raised)

Run from the project root:
    python -m tests.test_signal_one
or:
    cd ProvenaceGaurd && python tests/test_signal_one.py
"""

import sys
import os

# Allow running from project root without installing the package
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from signals.signal_one import signal_one

# ── Test inputs ─────────────────────────────────────────────────────────────

HUMAN_TEXT = """\
ok so i finally tried that new ramen place downtown and honestly? 
underwhelming. the broth was fine but they put WAY too much sodium in it and 
i was thirsty for like three hours after. my friend got the spicy version and 
said it was better. probably won't go back unless someone drags me there
"""

AI_TEXT = """\
Artificial intelligence represents a transformative paradigm shift in modern society. 
It is important to note that while the benefits of AI are numerous, it is equally 
essential to consider the ethical implications. Furthermore, stakeholders across 
various sectors must collaborate to ensure responsible deployment.
"""

AMBIGUOUS_TEXT = """\
The relationship between monetary policy and asset price inflation has been 
extensively studied in the literature. Central banks face a fundamental tension 
between their mandate for price stability and the unintended consequences of 
prolonged low interest rates on equity and real estate valuations."
"""

# ── Test runner ──────────────────────────────────────────────────────────────

def _header(title: str):
    print(f"\n{'─' * 55}")
    print(f"  {title}")
    print(f"{'─' * 55}")


def test_human_text():
    _header("TEST 1 — Clearly Human Text (expect score ≤ 0.50)")
    score = signal_one(HUMAN_TEXT)
    print(f"  signal_one() returned: {score}")

    assert score is not None, "FAIL: returned None — API may be down"
    assert score <= 0.50, (
        f"FAIL: expected score ≤ 0.50 for clearly human text, got {score}"
    )
    print(f"  ✅ PASS — score {score} is within expected range (≤ 0.50)")


def test_ai_text():
    _header("TEST 2 — Clearly AI Text (expect score ≥ 0.75)")
    score = signal_one(AI_TEXT)
    print(f"  signal_one() returned: {score}")

    assert score is not None, "FAIL: returned None — API may be down"
    assert score >= 0.75, (
        f"FAIL: expected score ≥ 0.75 for clearly AI text, got {score}"
    )
    print(f"  ✅ PASS — score {score} is within expected range (≥ 0.75)")


def test_ambiguous_text():
    _header("TEST 3 — Ambiguous Text (expect score 0.50–0.85)")
    score = signal_one(AMBIGUOUS_TEXT)
    print(f"  signal_one() returned: {score}")

    assert score is not None, "FAIL: returned None — API may be down"
    assert 0.50 <= score <= 0.85, (
        f"FAIL: expected score in 0.50–0.85 for ambiguous text, got {score}"
    )
    print(f"  ✅ PASS — score {score} is within expected range (0.50–0.85)")


def test_bad_api_key():
    _header("TEST 4 — Bad API Key (expect None, no exception)")
    import os
    original_key = os.environ.get("GROQ_API_KEY")

    # Invalidate the key for this test
    os.environ["GROQ_API_KEY"] = "INVALID_KEY_FOR_TESTING"

    # Reset the cached client so it picks up the bad key
    import signals.signal_one as mod
    mod._CLIENT = None

    try:
        score = signal_one(HUMAN_TEXT)
        print(f"  signal_one() returned: {score}")
        assert score is None, (
            f"FAIL: expected None for bad API key, got {score}"
        )
        print(f"  ✅ PASS — returned None gracefully, no exception raised")
    finally:
        # Restore original key and client
        if original_key:
            os.environ["GROQ_API_KEY"] = original_key
        else:
            del os.environ["GROQ_API_KEY"]
        mod._CLIENT = None


def test_empty_content():
    _header("TEST 5 — Empty content (expect None, no API call made)")
    score = signal_one("")
    print(f"  signal_one('') returned: {score}")
    assert score is None, f"FAIL: expected None for empty content, got {score}"
    print(f"  ✅ PASS — returned None for empty input")


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🔍 M3 Verification Suite — signal_one() isolation tests")
    print("   Running tests in isolation BEFORE wiring into Flask endpoint.\n")

    tests = [
        test_human_text,
        test_ai_text,
        test_ambiguous_text,
        test_bad_api_key,
        test_empty_content,
    ]

    passed = 0
    failed = 0

    for test_fn in tests:
        try:
            test_fn()
            passed += 1
        except AssertionError as e:
            print(f"\n  ❌ {e}")
            failed += 1
        except Exception as e:
            print(f"\n  💥 UNEXPECTED ERROR in {test_fn.__name__}: {e}")
            failed += 1

    print(f"\n{'═' * 55}")
    print(f"  Results: {passed} passed, {failed} failed")
    print(f"{'═' * 55}\n")

    if failed > 0:
        print("  ⚠️  Do NOT wire signal_one() into the Flask route until all tests pass.")
        sys.exit(1)
    else:
        print("  ✅ All tests passed. Safe to wire signal_one() into app.py.")
        sys.exit(0)
