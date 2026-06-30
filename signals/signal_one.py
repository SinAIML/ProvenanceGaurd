"""
Signal 1 — LLM Semantic Assessment via Groq API
================================================
Model: llama-3.3-70b-versatile (via Groq API)

What it measures:
  1. Semantic Coherence  — AI text is unnaturally flawless and on-topic
  2. Rhetorical Predictability — AI text follows predictable 5-paragraph templates
  3. Common Statistical Tropes — AI over-uses words like "delve", "tapestry", "nuanced"

Returns:
  float in [0.0, 1.0] where 1.0 = almost certainly AI-generated
  None if the Groq API is unreachable or times out (graceful degradation)
"""

import os
import json
import re

from groq import Groq, APITimeoutError, APIConnectionError, APIStatusError
from dotenv import load_dotenv

load_dotenv()

_CLIENT = None

DETECTION_PROMPT = """You are an expert AI-content detection system. Analyze the following text across three dimensions and return a single JSON object — nothing else.

DIMENSIONS TO SCORE (each from 0.0 to 1.0, where 1.0 = strongly AI-generated):

1. semantic_coherence
   Score HIGH (→ 1.0) if: the ideas flow perfectly from sentence to sentence with no tangents, gaps, or intuitive leaps — unnaturally consistent.
   Score LOW (→ 0.0) if: the text is messy, contradictory, goes on tangents, or makes unexplained conceptual jumps — like a real human thinks.

2. rhetorical_predictability
   Score HIGH (→ 1.0) if: the text follows a standard template — clear thesis, transition words like "First", "Furthermore", "In conclusion" — highly foreseeable structure.
   Score LOW (→ 0.0) if: the structure is surprising — opens with an anecdote, buries the main point, ends abruptly, or ignores conventional essay structure.

3. statistical_tropes
   Score HIGH (→ 1.0) if: the text contains AI-favoured vocabulary or hedging phrases such as: "delve", "tapestry", "nuanced", "crucial", "paradigm", "multifaceted", "underscore", "it is important to note that", "in today's rapidly evolving", "ultimately, it is a complex issue".
   Score LOW (→ 0.0) if: the vocabulary is personal, idiosyncratic, colloquial, or contains slang/typos.

TEXT TO ANALYZE:
\"\"\"
{content}
\"\"\"

Respond ONLY with this JSON object, no explanation, no markdown:
{{"semantic_coherence": <float>, "rhetorical_predictability": <float>, "statistical_tropes": <float>}}"""

WEIGHTS = {
    "semantic_coherence": 0.35,
    "rhetorical_predictability": 0.35,
    "statistical_tropes": 0.30,
}


def _get_client() -> Groq:
    """Lazily initialise the Groq client so the module can be imported without a key."""
    global _CLIENT
    if _CLIENT is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError("GROQ_API_KEY is not set in environment or .env file.")
        _CLIENT = Groq(api_key=api_key)
    return _CLIENT


def _parse_scores(raw: str) -> dict:
    """Extract the JSON object from the model response, stripping any surrounding text."""
    # Try direct parse first
    try:
        return json.loads(raw.strip())
    except json.JSONDecodeError:
        pass

    # Fallback: find the first {...} block
    match = re.search(r"\{[^{}]+\}", raw, re.DOTALL)
    if match:
        return json.loads(match.group())

    raise ValueError(f"Could not parse JSON from model response: {raw!r}")


def signal_one(content: str) -> float | None:
    """
    Call the Groq API to semantically assess the likelihood that `content`
    was AI-generated.

    Parameters
    ----------
    content : str
        The text to analyse.

    Returns
    -------
    float | None
        A score in [0.0, 1.0] (1.0 = high AI likelihood),
        or None if the API is unreachable / times out (graceful degradation).
    """
    if not content or not content.strip():
        return None

    try:
        client = _get_client()

        chat_completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "user",
                    "content": DETECTION_PROMPT.format(content=content.strip()),
                }
            ],
            temperature=0.0,   # deterministic scoring
            max_tokens=128,
            timeout=15,        # 15-second hard timeout
        )

        raw = chat_completion.choices[0].message.content
        scores = _parse_scores(raw)

        # Validate all expected keys exist and are numeric
        weighted = 0.0
        for key, weight in WEIGHTS.items():
            value = float(scores[key])
            value = max(0.0, min(1.0, value))   # clamp to [0, 1]
            weighted += value * weight

        return round(weighted, 4)

    except (APITimeoutError, APIConnectionError) as e:
        print(f"[signal_one] Groq API unavailable — graceful degradation. Reason: {e}")
        return None

    except APIStatusError as e:
        print(f"[signal_one] Groq API error {e.status_code} — graceful degradation. Reason: {e.message}")
        return None

    except (ValueError, KeyError, TypeError) as e:
        print(f"[signal_one] Response parsing failed — graceful degradation. Reason: {e}")
        return None
