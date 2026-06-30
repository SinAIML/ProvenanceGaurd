"""
Signal 2 — Local Stylometric Heuristics
========================================
Pure Python — no external API calls. Combines two sub-signals:

  1. Burstiness (Structural Rhythm)
     Measures the coefficient of variation (std_dev / mean) of sentence
     lengths in words. AI text tends to be uniformly paced (low CV →
     high AI likelihood). Human text is "spiky" (high CV → low AI
     likelihood).

  2. Trope Density
     Counts the concentration of words and phrases that LLMs are
     statistically over-disposed to generate (e.g. "delve", "tapestry",
     "it is important to note that"). High density → high AI likelihood.

Returns:
  float in [0.0, 1.0] where 1.0 = strongly AI-generated
  None for empty or whitespace-only input
"""

import re
import statistics

# ── AI vocabulary / phrase tropes ─────────────────────────────────────────────

AI_TROPE_WORDS = {
    "delve", "tapestry", "nuanced", "nuance", "crucial", "paradigm",
    "multifaceted", "underscore", "underscores", "foster", "fosters",
    "realm", "leverage", "leveraging", "pivotal", "holistic", "synergy",
    "innovative", "robust", "seamless", "transformative", "cutting-edge",
    "stakeholder", "stakeholders", "utilize", "utilizes", "facilitate",
    "facilitates", "streamline", "streamlines", "furthermore", "moreover",
    "nevertheless", "consequently", "comprehensively", "intricately",
}

AI_TROPE_PHRASES = [
    "it is important to note",
    "it is worth noting",
    "in today's rapidly evolving",
    "in today's digital landscape",
    "in conclusion",
    "a complex issue",
    "cannot be overstated",
    "needless to say",
    "as previously mentioned",
    "at the end of the day",
    "in a world where",
    "rapidly changing landscape",
    "in summary",
]


# ── Sub-signal 1: Burstiness ──────────────────────────────────────────────────

def _split_sentences(text: str) -> list[str]:
    """Split text into sentences on . ! ? followed by whitespace or end."""
    parts = re.split(r'[.!?]+(?:\s+|$)', text.strip())
    return [p.strip() for p in parts if p.strip()]


def _burstiness_score(text: str) -> float:
    """
    Low coefficient-of-variation → uniform pacing → AI-like → high score.
    High CV → bursty → human-like → low score.

    Returns float in [0.0, 1.0].
    """
    sentences = _split_sentences(text)

    if len(sentences) < 2:
        return 0.5  # insufficient data — neutral

    lengths = [len(s.split()) for s in sentences]

    mean = statistics.mean(lengths)
    if mean == 0:
        return 0.5

    std_dev = statistics.stdev(lengths) if len(lengths) > 1 else 0.0
    cv = std_dev / mean  # coefficient of variation

    # Empirical mapping: CV 0.0 (perfectly uniform) → AI score 1.0
    #                    CV 1.0+ (very bursty)       → AI score ~0.0
    # Uses a capped inverse curve: score = 1 / (1 + cv * 2.5)
    score = 1.0 / (1.0 + cv * 2.5)
    return round(max(0.0, min(1.0, score)), 4)


# ── Sub-signal 2: Trope Density ───────────────────────────────────────────────

def _trope_score(text: str) -> float:
    """
    High trope density → AI-like → high score.
    Returns float in [0.0, 1.0].
    """
    text_lower = text.lower()
    words = re.findall(r'\b[a-z]+\b', text_lower)
    total_words = len(words)

    if total_words == 0:
        return 0.0

    # Word-level tropes
    trope_word_hits = sum(1 for w in words if w in AI_TROPE_WORDS)
    word_density = trope_word_hits / total_words

    # Phrase-level tropes (weighted more heavily per match)
    trope_phrase_hits = sum(1 for phrase in AI_TROPE_PHRASES if phrase in text_lower)
    # Normalise phrase hits per 100 words
    phrase_density = (trope_phrase_hits * 2) / max(1, total_words / 50)

    combined = (word_density * 0.5) + (phrase_density * 0.5)

    # Normalise: density of ~0.05 or above is very high → clamp at 1.0
    normalized = min(1.0, combined / 0.05)
    return round(normalized, 4)


# ── Public interface ──────────────────────────────────────────────────────────

def signal_two(content: str) -> float | None:
    """
    Compute the stylometric heuristics AI-detection score.

    Combines:
      - Burstiness score (weight 0.50)
      - Trope density score (weight 0.50)

    Parameters
    ----------
    content : str
        The text to analyse.

    Returns
    -------
    float | None
        A score in [0.0, 1.0] (1.0 = high AI likelihood),
        or None for empty / whitespace-only input.
    """
    if not content or not content.strip():
        return None

    b_score = _burstiness_score(content)
    t_score = _trope_score(content)

    combined = (b_score * 0.50) + (t_score * 0.50)
    return round(max(0.0, min(1.0, combined)), 4)
