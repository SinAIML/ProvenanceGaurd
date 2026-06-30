"""
End-to-End Tests — Full system pipeline
=========================================
Tests the complete Provenance Guard flow from submission to appeal,
using the Flask test client.

Flow under test:
  POST /submit → GET /status (classified) → POST /appeal
  → GET /status (under_review) → GET /log

NOTE: This suite makes a real call to signal_one() (Groq API).
      Ensure GROQ_API_KEY is set in .env before running.

Run from the project root:
    python tests/test_e2e.py
"""

import sys
import os
import time
import json

# Use a test-only database
os.environ["DB_PATH"] = "test_e2e.db"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import init_db
from app import app

init_db()
client = app.test_client()

CONTENT_ID = f"e2e_{int(time.time())}"
USER_ID    = "e2e_test_user"


def _submit(payload: dict) -> tuple[dict, int]:
    r = client.post("/submit", data=json.dumps(payload), content_type="application/json")
    return r.get_json(), r.status_code


def _appeal(payload: dict) -> tuple[dict, int]:
    r = client.post("/appeal", data=json.dumps(payload), content_type="application/json")
    return r.get_json(), r.status_code


def _status(content_id: str) -> tuple[dict, int]:
    r = client.get(f"/status/{content_id}")
    return r.get_json(), r.status_code


def _log() -> tuple[dict, int]:
    r = client.get("/log")
    return r.get_json(), r.status_code


def _header(title: str):
    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print(f"{'─' * 60}")


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_submit_returns_full_result():
    _header("E2E TEST 1 — POST /submit returns complete result")
    body, status = _submit({
        "content":    "The sun dipped below the horizon in hues of amber. I sat on the porch, coffee in hand, watching the street go quiet.",
        "user_id":    USER_ID,
        "content_id": CONTENT_ID,
        "request_id": "req_e2e_001",
    })
    print(f"  HTTP {status}")
    print(f"  attribution_result: {body.get('attribution_result')}")
    print(f"  confidence_score:   {body.get('confidence_score')}")
    print(f"  transparency_label: {body.get('transparency_label')}")
    print(f"  warnings:           {body.get('warnings')}")

    assert status == 200, f"FAIL: expected 200, got {status}\n{body}"
    assert body["attribution_result"] in ("human-written", "unsure", "AI-generated")
    assert body["confidence_score"] is not None
    assert body["transparency_label"] is not None
    assert body["content_id"] == CONTENT_ID
    print(f"  ✅ PASS")


def test_status_after_submit():
    _header("E2E TEST 2 — GET /status shows 'classified' after submit")
    time.sleep(0.5)  # allow async audit log write
    body, status = _status(CONTENT_ID)
    print(f"  HTTP {status}  body={body}")
    assert status == 200, f"FAIL: {status}"
    assert body["status"] == "classified"
    assert body["attribution_result"] in ("human-written", "unsure", "AI-generated")
    print(f"  ✅ PASS")


def test_status_404_for_unknown():
    _header("E2E TEST 3 — GET /status returns 404 for unknown content_id")
    body, status = _status("completely_made_up_id_xyz")
    print(f"  HTTP {status}  body={body}")
    assert status == 404
    print(f"  ✅ PASS")


def test_appeal_changes_status():
    _header("E2E TEST 4 — POST /appeal changes status to 'under_review'")
    body, status = _appeal({
        "content_id": CONTENT_ID,
        "user_id":    USER_ID,
        "reasoning":  "I wrote this myself. The porch scene is from my journal.",
    })
    print(f"  Appeal response: HTTP {status}  body={body}")
    assert status == 200, f"FAIL: {status}\n{body}"
    assert body["status"] == "under_review"

    time.sleep(0.4)  # allow async DB update

    status_body, status_code = _status(CONTENT_ID)
    print(f"  Status after appeal: {status_body}")
    assert status_code == 200
    assert status_body["status"] == "under_review"
    print(f"  ✅ PASS")


def test_log_contains_submission():
    _header("E2E TEST 5 — GET /log contains the submitted entry")
    body, status = _log()
    print(f"  HTTP {status}  count={body.get('count')}")
    assert status == 200
    assert body["count"] > 0

    ids = [e["content_id"] for e in body["entries"]]
    assert CONTENT_ID in ids, f"FAIL: {CONTENT_ID} not found in log entries: {ids}"
    print(f"  ✅ PASS — content_id found in audit log")


def test_log_entry_has_appeal_reasoning():
    _header("E2E TEST 6 — Audit log entry has appeal_reasoning after appeal")
    body, _ = _log()
    entry = next((e for e in body["entries"] if e["content_id"] == CONTENT_ID), None)
    assert entry is not None, "FAIL: entry not found in log"
    print(f"  Entry status:          {entry['status']}")
    print(f"  Entry appeal_reasoning: {entry.get('appeal_reasoning')}")
    assert entry["status"] == "under_review"
    assert entry["appeal_reasoning"] is not None
    print(f"  ✅ PASS")


def test_submit_validation_400():
    _header("E2E TEST 7 — POST /submit with missing fields → 400")
    body, status = _submit({"content": "some text"})
    print(f"  HTTP {status}  error_code={body.get('error', {}).get('code')}")
    assert status == 400
    assert body["error"]["code"] == "VALIDATION_FAILED"
    print(f"  ✅ PASS")


def test_all_three_label_values_are_reachable():
    _header("E2E TEST 8 — All 3 label values are logically reachable")
    from signals.label import assign_label
    labels = {
        assign_label(0.40)["attribution_result"],
        assign_label(0.85)["attribution_result"],
        assign_label(0.97)["attribution_result"],
    }
    print(f"  Reachable labels: {labels}")
    assert "human-written" in labels
    assert "unsure" in labels
    assert "AI-generated" in labels
    print(f"  ✅ PASS — all 3 label variants confirmed reachable")


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🔍 End-to-End Test Suite — Full system pipeline")
    print("   (Makes real Groq API call — ensure GROQ_API_KEY is set)\n")

    tests = [
        test_submit_returns_full_result,
        test_status_after_submit,
        test_status_404_for_unknown,
        test_appeal_changes_status,
        test_log_contains_submission,
        test_log_entry_has_appeal_reasoning,
        test_submit_validation_400,
        test_all_three_label_values_are_reachable,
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
            import traceback
            traceback.print_exc()
            failed += 1

    print(f"\n{'═' * 60}")
    print(f"  Results: {passed} passed, {failed} failed")
    print(f"{'═' * 60}\n")

    # Cleanup test DB
    try:
        os.remove("test_e2e.db")
    except FileNotFoundError:
        pass

    sys.exit(1 if failed > 0 else 0)
