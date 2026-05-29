from __future__ import annotations

import re
from typing import Optional

WORD_TO_NUM: dict[str, int] = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15,
}

# Regex alternation of all word-numbers (e.g. "zero|one|two|...")
WN = "|".join(WORD_TO_NUM)

def to_num(value: str) -> Optional[float]:
    """Convert a digit string *or* a word-number to float, or return None."""
    v = value.strip().lower()
    if v in WORD_TO_NUM:
        return float(WORD_TO_NUM[v])
    try:
        return float(v)
    except ValueError:
        return None
    