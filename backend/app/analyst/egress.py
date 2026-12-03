"""Egress check (Feature 019): what may never reach a hosted model or a prompt pack. Stdlib only.

The tools emit only facts and passages, so this is a belt-and-braces guard on the final prompt text: a PAN (or its masked form) is
refused outright. Account and source names, typed balances and raw trade rows are kept out structurally (no tool emits them) and
by tests; they have no fixed shape to scan for.
"""

import re

_PAN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_MASKED = re.compile(r"\bX{5}[0-9]{4}[A-Z]\b")


def egress_violations(text: str) -> list[str]:
    found = []
    if _PAN.search(text):
        found.append("a PAN-shaped value")
    if _MASKED.search(text):
        found.append("a masked PAN")
    return found
