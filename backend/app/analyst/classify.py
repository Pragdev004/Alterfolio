"""Deterministic keyword intent rules. No LLM, no clock."""

import re

INTENTS = ("bias_cost", "luck_test", "regime_split", "backtest", "digital_auditor", "fundamental_researcher")
DOCS_ONLY = "docs_only"
_RULES = {
    "bias_cost": re.compile(r"\b(bias(es)?|disposition|behaviou?r(al)?|cost of|holding too long)\b", re.IGNORECASE),
    "luck_test": re.compile(r"\b(luck|lucky|unlucky|random|chance|skill)\b", re.IGNORECASE),
    "regime_split": re.compile(r"\b(regimes?|bull|bear|market phase)\b", re.IGNORECASE),
    "backtest": re.compile(r"\b(back-?tests?|back-?tested|strateg(y|ies)|simulat\w*)\b", re.IGNORECASE),
    # Feature 019: narrow on purpose, so the frozen 015 tuning set routes exactly as before.
    "digital_auditor": re.compile(r"\b(audit(?:ed|ing)?|ledger (?:consistency|health|check)|data quality|statutory|fee leakage|"
                                  r"charges? (?:paid|leak\w*)|how much (?:did i pay|in charges))\b", re.IGNORECASE),
    "fundamental_researcher": re.compile(r"\b(fundamentals?|filings?|annual report|business model|earnings call|"
                                         r"research (?:my|this|the) (?:holding|position|stock|company))\b", re.IGNORECASE),
}
# An audit reads the whole picture: the auditor adds its own ledger and charge facts to the bias and luck results.
_ALSO = {"digital_auditor": ("bias_cost", "luck_test")}


def classify(question: str) -> tuple[str, ...]:
    """Matching quant intents in fixed order, or ("docs_only",) when none match."""
    matched = {intent for intent in INTENTS if _RULES[intent].search(question)}
    for intent in tuple(matched):
        matched.update(_ALSO.get(intent, ()))
    found = tuple(intent for intent in INTENTS if intent in matched)
    return found or (DOCS_ONLY,)
