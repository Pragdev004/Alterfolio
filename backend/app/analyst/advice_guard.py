"""Non-advisory guard (Feature 019, D4). Stdlib only, deterministic. Complements `harness.style_errors` (buy/sell/hold advice):
this rejects predictions, price targets and valuation calls, in every tool's drafts and in pasted prompt-pack answers.

Observations about the past are allowed ("the price fell", "the cost was ..."). A sentence that negates a prediction word
("this does not predict future returns") is not flagged for that word, but a price target or a valuation call always is.
"""

import re

_ALWAYS = (
    re.compile(r"\b(?:price|share|stock)\s+target\b|\btarget\s+price\b", re.IGNORECASE),
    re.compile(r"\b(?:under|over)[- ]?valued\b|\bgood\s+buy\b|\bstrong\s+buy\b|\bworth\s+(?:buying|selling|holding)\b|\bmultibagger\b",
               re.IGNORECASE),
    re.compile(r"\b(?:will|is going to|are going to|could|might|likely to|expected to|set to|poised to|bound to)\s+(?:\w+\s+){0,2}"
               r"(?:rise|rises|fall|falls|drop|drops|go up|go down|increase|decrease|climb|surge|rally|crash|appreciate|"
               r"outperform|underperform|double|beat the market|recover)\b", re.IGNORECASE),
    re.compile(r"\bfuture\s+(?:price|returns?|gains?|performance)\s+(?:will|is|are)\b", re.IGNORECASE),
    # Feature 021: a checklist is not a valuation. Intrinsic or fair value, a margin-of-safety call and "buy below/at" are valuation calls.
    re.compile(r"\b(?:intrinsic|fair)\s+(?:value|price)\b|\bmargin\s+of\s+safety\b|\bbuy\s+(?:below|under|at|around)\b|\bbargain\b"
               r"|\bbuying\s+opportunity\b", re.IGNORECASE),
)
_FORWARD = re.compile(r"\b(?:predict\w*|forecast\w*|projection|projected|outlook)\b", re.IGNORECASE)
_NEGATION = re.compile(r"\b(?:not|no|never|cannot|nothing|without|neither|nor)\b|n't", re.IGNORECASE)
_SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")
MESSAGE = "price predictions, targets and valuation calls are not allowed; describe past results only"


def prediction_errors(text: str) -> list[str]:
    """[] when the text makes no prediction, price target or valuation call; otherwise one fixed message."""
    for sentence in _SENTENCES.split(text):
        if any(p.search(sentence) for p in _ALWAYS):
            return [MESSAGE]
        if _FORWARD.search(sentence) and not _NEGATION.search(sentence):
            return [MESSAGE]
    return []
