"""
Provenance Guard — app.py
=========================
Flask API — fully wired M3 + M4 + M5.

  ✅ Step 1: Request validation
  ✅ Step 2: Signal 1 (Groq LLM semantic assessment)
  ✅ Step 3: Signal 2 (stylometric heuristics)
  ✅ Step 4: Confidence scoring (60/40 weighted average)
  ✅ Step 5: Transparency label assignment
  ✅ Step 6: Audit log (async fire-and-forget)
  ✅ Step 7: Return structured response

Endpoints:
  POST /submit              — classify a piece of content
  POST /appeal              — dispute a classification result
  GET  /status/<content_id> — check classification / appeal status
  GET  /log                 — retrieve recent audit log entries (admin)
"""

import os
import threading

from flask import Flask, request, jsonify
from dotenv import load_dotenv

from signals.signal_one import signal_one
from signals.signal_two import signal_two
from signals.confidence import compute_confidence
from signals.label import assign_label
from db import init_db, write_log, update_appeal, get_entry, get_recent_logs
from rate_limiter import limiter

load_dotenv()

app = Flask(__name__)

# Initialise the SQLite audit log table on startup
init_db()

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

REQUIRED_SUBMIT_FIELDS = ["content", "user_id", "content_id", "request_id"]
REQUIRED_APPEAL_FIELDS = ["content_id", "user_id", "reasoning"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _error_400(missing_fields: list[str]) -> tuple:
    """Standardised 400 payload for missing required fields."""
    return (
        jsonify({
            "error": {
                "code": "VALIDATION_FAILED",
                "message": "The request payload is missing required fields.",
                "details": [
                    {
                        "field": f,
                        "issue": "Field is required but was completely omitted or empty.",
                    }
                    for f in missing_fields
                ],
            }
        }),
        400,
    )


def _error_429(retry_after: int) -> tuple:
    """Standardised 429 payload with Retry-After."""
    response = jsonify({
        "error": {
            "code": "RATE_LIMIT_EXCEEDED",
            "message": "You have exceeded the request limit for this endpoint.",
            "retry_after_seconds": retry_after,
        }
    })
    response.headers["Retry-After"] = str(retry_after)
    return response, 429


# ---------------------------------------------------------------------------
# POST /submit
# ---------------------------------------------------------------------------

@app.route("/submit", methods=["POST"])
def submit():
    """
    Content submission endpoint.

    Internal flow (Steps 1-7 from planning.md):
      1. Validate required fields.
      2. Rate-limit check (10 req / 60 s per user).
      3. Run Signal 1 — Groq LLM semantic assessment.
      4. Run Signal 2 — local stylometric heuristics.
      5. Compute confidence score (weighted average).
      6. Assign transparency label.
      7. Write audit log entry (async fire-and-forget).
      8. Return 200 OK with attribution result.
    """
    body = request.get_json(silent=True)

    # ── Step 1: Validate ─────────────────────────────────────────────────────
    if not body:
        return jsonify({
            "error": {
                "code": "VALIDATION_FAILED",
                "message": "Request body must be valid JSON.",
                "details": [],
            }
        }), 400

    missing = [f for f in REQUIRED_SUBMIT_FIELDS if not body.get(f, "").strip()]
    if missing:
        return _error_400(missing)

    content    = body["content"].strip()
    user_id    = body["user_id"].strip()
    content_id = body["content_id"].strip()

    # ── Step 2: Rate limit ────────────────────────────────────────────────────
    allowed, retry_after = limiter.check(user_id, "submit")
    if not allowed:
        return _error_429(retry_after)

    warnings = []

    # ── Step 3: Signal 1 — Groq LLM semantic assessment ──────────────────────
    llm_score = signal_one(content)

    if llm_score is None:
        warnings.append({
            "signal": "signal_1",
            "message": "LLM detection signal unavailable. Confidence based on Signal 2 only.",
        })

    # ── Step 4: Signal 2 — local stylometric heuristics ──────────────────────
    s2_score = signal_two(content)

    if s2_score is None:
        warnings.append({
            "signal": "signal_2",
            "message": "Stylometric signal returned None (content too short?).",
        })

    # ── Step 5: Confidence scoring ────────────────────────────────────────────
    confidence_score = compute_confidence(llm_score, s2_score)

    # ── Step 6: Assign transparency label ────────────────────────────────────
    label = assign_label(confidence_score)
    attribution_result = label["attribution_result"]
    transparency_label = label["transparency_label"]

    # ── Step 7: Audit log — async fire-and-forget ─────────────────────────────
    log_payload = {
        "content_id":    content_id,
        "creator_id":    user_id,
        "attribution":   attribution_result,
        "confidence":    confidence_score,
        "llm_score":     llm_score,
        "signal_2_score": s2_score,
    }
    threading.Thread(target=write_log, args=(log_payload,), daemon=True).start()

    # ── Step 8: Return response ───────────────────────────────────────────────
    return jsonify({
        "content_id":         content_id,
        "attribution_result": attribution_result,
        "confidence_score":   confidence_score,
        "transparency_label": transparency_label,
        "warnings":           warnings,
    }), 200


# ---------------------------------------------------------------------------
# POST /appeal
# ---------------------------------------------------------------------------

@app.route("/appeal", methods=["POST"])
def appeal():
    """
    Appeal endpoint — dispute a classification result.

    Internal flow:
      1. Validate required fields (content_id, user_id, reasoning).
      2. Rate-limit check (3 req / 60 s per user).
      3. Look up content_id in audit log → 404 if not found.
      4. Verify user_id matches the original submitter → 400 if mismatch.
      5. Update audit log status to 'under_review' (async).
      6. Return 200 OK confirmation.
    """
    body = request.get_json(silent=True)

    # ── Step 1: Validate ─────────────────────────────────────────────────────
    if not body:
        return jsonify({
            "error": {
                "code": "VALIDATION_FAILED",
                "message": "Request body must be valid JSON.",
                "details": [],
            }
        }), 400

    missing = [f for f in REQUIRED_APPEAL_FIELDS if not body.get(f, "").strip()]
    if missing:
        return _error_400(missing)

    content_id = body["content_id"].strip()
    user_id    = body["user_id"].strip()
    reasoning  = body["reasoning"].strip()

    # ── Step 2: Rate limit ────────────────────────────────────────────────────
    allowed, retry_after = limiter.check(user_id, "appeal")
    if not allowed:
        return _error_429(retry_after)

    # ── Step 3: Look up content_id ────────────────────────────────────────────
    entry = get_entry(content_id)
    if entry is None:
        return jsonify({
            "error": {
                "code": "NOT_FOUND",
                "message": f"No classification record found for content_id '{content_id}'.",
            }
        }), 404

    # ── Step 4: Verify user_id matches creator ────────────────────────────────
    if entry["creator_id"] != user_id:
        return jsonify({
            "error": {
                "code": "VALIDATION_FAILED",
                "message": "The user_id does not match the original submitter of this content.",
                "details": [
                    {
                        "field": "user_id",
                        "issue": "user_id mismatch — you can only appeal your own submissions.",
                    }
                ],
            }
        }), 400

    # ── Step 5: Update audit log (async fire-and-forget) ──────────────────────
    threading.Thread(
        target=update_appeal,
        args=(content_id, reasoning),
        daemon=True,
    ).start()

    # ── Step 6: Return confirmation ───────────────────────────────────────────
    return jsonify({
        "content_id": content_id,
        "status":     "under_review",
        "message":    "Your appeal has been received. The submission has been flagged for manual review.",
    }), 200


# ---------------------------------------------------------------------------
# GET /status/<content_id>
# ---------------------------------------------------------------------------

@app.route("/status/<content_id>", methods=["GET"])
def status(content_id: str):
    """
    Status polling endpoint.
    Returns the current classification status and result for a content_id.
    """
    user_id = request.args.get("user_id", "anonymous")
    allowed, retry_after = limiter.check(user_id, "status")
    if not allowed:
        return _error_429(retry_after)

    entry = get_entry(content_id)
    if entry is None:
        return jsonify({
            "error": {
                "code": "NOT_FOUND",
                "message": f"No record found for content_id '{content_id}'.",
            }
        }), 404

    if entry["status"] == "classified":
        return jsonify({
            "content_id":         content_id,
            "status":             "classified",
            "attribution_result": entry["attribution"],
            "confidence_score":   entry["confidence"],
        }), 200

    # under_review
    return jsonify({
        "content_id":       content_id,
        "status":           "under_review",
        "appeal_reasoning": entry.get("appeal_reasoning"),
        "last_updated":     entry["timestamp"],
    }), 200


# ---------------------------------------------------------------------------
# GET /log
# ---------------------------------------------------------------------------

@app.route("/log", methods=["GET"])
def log():
    """
    Audit log retrieval endpoint.
    Returns the 10 most recent audit log entries (newest first).
    """
    limit = min(int(request.args.get("limit", 10)), 50)
    entries = get_recent_logs(limit=limit)
    return jsonify({"count": len(entries), "entries": entries}), 200


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True, port=5000)
