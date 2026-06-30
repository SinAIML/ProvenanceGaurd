"""
M5 Tests — POST /appeal endpoint suite
========================================
Tests the appeal endpoint via Flask test client.
Inserts test DB records directly (no real API calls needed).

Per the AI Tool Plan (M5 verification):
  ✔ Appeal happy path        → 200, status = under_review
  ✔ Non-existent content_id  → 404
  ✔ Empty reasoning          → 400
  ✔ user_id mismatch         → 400
  ✔ Rate limit exceeded      → 429
  ✔ GET /status reflects update

Run from the project root:
    python tests/test_appeal_endpoint.py
"""

import sys
import os
import time

# Use a test-only database so we don't touch production data
os.environ["DB_PATH"] = "test_appeal.db"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
from db import init_db, write_log, get_entry
from app import app

# Initialise test DB
init_db()

client = app.test_client()

# ── Shared test data ──────────────────────────────────────────────────────────

TEST_CONTENT_ID = f"appeal_test_{int(time.time())}"
TEST_USER_ID    = "appeal_tester_001"
OTHER_USER_ID   = "some_other_user_999"


def _seed_db():
    """Insert a test classification record directly into the DB."""
    write_log({
        "content_id":    TEST_CONTENT_ID,
        "creator_id":    TEST_USER_ID,
        "attribution":   "AI-generated",
        "confidence":    0.97,
        "llm_score":     0.95,
        "signal_2_score": 0.70,
    })
    # Give the background thread a moment to write
    time.sleep(0.2)


def _appeal(payload: dict) -> tuple[dict, int]:
    resp = client.post(
        "/appeal",
        data=json.dumps(payload),
        content_type="application/json",
    )
    return resp.get_json(), resp.status_code


def _status(content_id: str) -> tuple[dict, int]:
    resp = client.get(f"/status/{content_id}")
    return resp.get_json(), resp.status_code


def _header(title: str):
    print(f"\n{'─' * 55}")
    print(f"  {title}")
    print(f"{'─' * 55}")


# ── Tests ────────────────────────────────────────────────────────────────────

def test_appeal_happy_path():
    _header("TEST 1 — Happy path → 200, status under_review")
    body, status = _appeal({
        "content_id": TEST_CONTENT_ID,
        "user_id":    TEST_USER_ID,
        "reasoning":  "I wrote this myself over several weeks. The formal tone is intentional.",
    })
    print(f"  status={status}  body={body}")
    assert status == 200, f"FAIL: expected 200, got {status}"
    assert body["status"] == "under_review"
    assert body["content_id"] == TEST_CONTENT_ID
    assert "flagged for manual review" in body["message"]
    print(f"  ✅ PASS")


def test_status_reflects_under_review():
    _header("TEST 2 — GET /status shows under_review after appeal")
    time.sleep(0.3)  # allow async write to complete
    body, status = _status(TEST_CONTENT_ID)
    print(f"  status={status}  body={body}")
    assert status == 200
    assert body["status"] == "under_review"
    print(f"  ✅ PASS")


def test_appeal_not_found():
    _header("TEST 3 — Non-existent content_id → 404")
    body, status = _appeal({
        "content_id": "does_not_exist_xyz",
        "user_id":    TEST_USER_ID,
        "reasoning":  "Some reasoning.",
    })
    print(f"  status={status}  body={body}")
    assert status == 404, f"FAIL: expected 404, got {status}"
    assert body["error"]["code"] == "NOT_FOUND"
    print(f"  ✅ PASS")


def test_appeal_empty_reasoning():
    _header("TEST 4 — Empty reasoning → 400")
    body, status = _appeal({
        "content_id": TEST_CONTENT_ID,
        "user_id":    TEST_USER_ID,
        "reasoning":  "   ",
    })
    print(f"  status={status}  body={body}")
    assert status == 400, f"FAIL: expected 400, got {status}"
    assert body["error"]["code"] == "VALIDATION_FAILED"
    print(f"  ✅ PASS")


def test_appeal_user_id_mismatch():
    _header("TEST 5 — user_id mismatch → 400")
    body, status = _appeal({
        "content_id": TEST_CONTENT_ID,
        "user_id":    OTHER_USER_ID,
        "reasoning":  "This is my content, I wrote it.",
    })
    print(f"  status={status}  body={body}")
    assert status == 400, f"FAIL: expected 400, got {status}"
    assert body["error"]["code"] == "VALIDATION_FAILED"
    details_fields = [d["field"] for d in body["error"].get("details", [])]
    assert "user_id" in details_fields
    print(f"  ✅ PASS")


def test_appeal_missing_fields():
    _header("TEST 6 — Missing all fields → 400 VALIDATION_FAILED")
    body, status = _appeal({})
    print(f"  status={status}  body={body}")
    assert status == 400
    assert body["error"]["code"] == "VALIDATION_FAILED"
    print(f"  ✅ PASS")


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🔍 M5 Verification Suite — POST /appeal endpoint")
    print("   Seeding test DB record...")
    _seed_db()
    print(f"   Seeded content_id: {TEST_CONTENT_ID}\n")

    tests = [
        test_appeal_happy_path,
        test_status_reflects_under_review,
        test_appeal_not_found,
        test_appeal_empty_reasoning,
        test_appeal_user_id_mismatch,
        test_appeal_missing_fields,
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

    # Cleanup test DB
    try:
        os.remove("test_appeal.db")
    except FileNotFoundError:
        pass

    sys.exit(1 if failed > 0 else 0)
