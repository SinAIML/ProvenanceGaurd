"""
Confidence Scorer
=================
Combines Signal 1 (LLM semantic) and Signal 2 (stylometric heuristics)
into a single confidence score using a weighted average.

Weights (per spec):
  llm_score      × 0.6  (LLM captures semantic intent more reliably)
  signal_2_score × 0.4

Fallback behaviour:
  - If Signal 1 failed (llm_score is None)  → use signal_2_score alone
  - If Signal 2 failed (signal_2_score is None) → use llm_score alone
  - If both failed                           → return None
"""


def compute_confidence(
    llm_score: float | None,
    signal_2_score: float | None,
) -> float | None:
    """
    Compute the final attribution confidence score.

    Parameters
    ----------
    llm_score : float | None
        Raw score from Signal 1 (Groq LLM). None if the API was unavailable.
    signal_2_score : float | None
        Raw score from Signal 2 (stylometric heuristics). None for empty input.

    Returns
    -------
    float | None
        Confidence score in [0.0, 1.0], or None if both signals are unavailable.
    """
    if llm_score is not None and signal_2_score is not None:
        score = (llm_score * 0.6) + (signal_2_score * 0.4)
    elif llm_score is not None:
        score = llm_score
    elif signal_2_score is not None:
        score = signal_2_score
    else:
        return None

    return round(max(0.0, min(1.0, score)), 4)
