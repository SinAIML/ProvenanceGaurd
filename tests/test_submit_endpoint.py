"""
M3 Integration Tests — POST /submit endpoint
=============================================
Tests the Flask endpoint over HTTP using the test client.
Checks that validation (Step 1) and the Signal 1 response shape
(Step 2) work correctly end-to-end.

Run from the project root:
    python tests/test_submit_endpoint.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
from app import app

client = app.test_client()


def _post(payload: dict) -> tuple[dict, int]:
    response = client.post(
        "/submit",
        data=json.dumps(payload),
        content_type="application/json",
    )
    return response.get_json(), response.status_code


def _header(title: str):
    print(f"\n{'─' * 55}")
    print(f"  {title}")
    print(f"{'─' * 55}")


# ── Validation tests ─────────────────────────────────────────────────────────

def test_missing_all_fields():
    _header("TEST 1 — Empty body → 400")
    body, status = _post({})
    assert status == 400, f"FAIL: expected 400, got {status}"
    assert body["error"]["code"] == "VALIDATION_FAILED"
    print(f"  ✅ PASS — 400 VALIDATION_FAILED for empty body")


def test_missing_content():
    _header("TEST 2 — Missing 'content' field → 400")
    body, status = _post({
        "user_id": "u1", "content_id": "c1", "request_id": "r1"
    })
    assert status == 400, f"FAIL: expected 400, got {status}"
    fields = [d["field"] for d in body["error"]["details"]]
    assert "content" in fields, f"FAIL: 'content' not listed in details. Got: {fields}"
    print(f"  ✅ PASS — 'content' correctly identified as missing")


def test_missing_user_id():
    _header("TEST 3 — Missing 'user_id' field → 400")
    body, status = _post({
        "content": "some text", "content_id": "c1", "request_id": "r1"
    })
    assert status == 400
    fields = [d["field"] for d in body["error"]["details"]]
    assert "user_id" in fields
    print(f"  ✅ PASS — 'user_id' correctly identified as missing")


def test_valid_request_returns_correct_shape():
    _header("TEST 4 — Valid request → 200 with correct response shape")
    body, status = _post({
        "content":    "This is a short test piece submitted for analysis.",
        "user_id":    "user_test",
        "content_id": "content_test_001",
        "request_id": "req_test_001",
    })
    print(f"  Response status: {status}")
    print(f"  Response body:   {json.dumps(body, indent=4)}")

    assert status == 200, f"FAIL: expected 200, got {status}"

    for key in ["content_id", "attribution_result", "confidence_score", "transparency_label"]:
        assert key in body, f"FAIL: '{key}' missing from response"

    assert body["content_id"] == "content_test_001"
    assert "_debug" in body, "FAIL: _debug block missing (M3 diagnostic)"
    assert "llm_score" in body["_debug"], "FAIL: llm_score not in _debug"

    print(f"  llm_score from Signal 1: {body['_debug']['llm_score']}")
    print(f"  warnings: {body['_debug']['warnings']}")
    print(f"  ✅ PASS — response shape is correct")


def test_non_json_body():
    _header("TEST 5 — Non-JSON body → 400")
    response = client.post(
        "/submit",
        data="this is not json",
        content_type="text/plain",
    )
    body = response.get_json()
    assert response.status_code == 400
    print(f"  ✅ PASS — 400 for non-JSON body")


# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🔍 M3 Integration Suite — POST /submit endpoint")
    print("   Tests validation (Step 1) and response shape (Step 2).\n")

    tests = [
        test_missing_all_fields,
        test_missing_content,
        test_missing_user_id,
        test_valid_request_returns_correct_shape,
        test_non_json_body,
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

    sys.exit(1 if failed > 0 else 0)
