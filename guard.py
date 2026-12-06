"""Layer 1 of the hybrid judge: plain-code checks that run BEFORE the AI judge.

Each check returns "wrong", "correct" or None. None means "not sure": the case goes to the AI judge.
A rule only answers when it can be certain; everything fuzzy (companies, schools, names) is left to the AI.
"""
import re

HEDGE = re.compile(r"\b(either|or|possibly|perhaps|maybe|likely|probably|not publicly known|unclear)\b", re.I)
YEAR = re.compile(r"\b(19|20)\d{2}\b")
RANGE = re.compile(r"\b(?:19|20)\d{2}\s*[-–/]\s*(?:19|20)?\d{2}\b")
EXACT_FIELDS = re.compile(r"handle|username|email|url|website|twitter|github|linkedin", re.I)


def _norm_exact(s: str) -> str:
    """Handles, emails and URLs: ignore a leading @, letter case, spaces, the scheme, "www.", a known profile host
    (github.com/, x.com/, twitter.com/, linkedin.com/in/) and a trailing slash."""
    s = s.strip().lower()
    s = re.sub(r"^https?://", "", s)
    s = re.sub(r"^www\.", "", s)
    s = re.sub(r"^(github\.com|x\.com|twitter\.com|linkedin\.com/in)/", "", s)
    return s.lstrip("@").rstrip("/")


def check(field: str, expected: str, actual: str) -> tuple[str | None, str]:
    """Return (verdict or None, reason)."""
    exp, act = expected.strip(), actual.strip()

    # 1. hedging: the answer offers several options or a guess, while the truth is one fact
    if HEDGE.search(act) and not HEDGE.search(exp):
        return "wrong", "hedged answer (several options or a guess)"

    # 2. exact fields: handles, emails, URLs must match exactly (apart from @, case, trailing /)
    if EXACT_FIELDS.search(field):
        return ("correct", "exact match") if _norm_exact(exp) == _norm_exact(act) else ("wrong", "exact field differs")

    # 3. years: a range for a single expected year, or a different year
    exp_years, act_years = YEAR.findall(exp), YEAR.findall(act)
    if RANGE.search(act) and not RANGE.search(exp):
        return "wrong", "a range where one year was expected"
    exp_full = re.findall(r"\b(?:19|20)\d{2}\b", exp)
    act_full = re.findall(r"\b(?:19|20)\d{2}\b", act)
    if exp_full and act_full and not set(exp_full) <= set(act_full):
        return "wrong", f"year {exp_full} not in answer {act_full}"

    # 4. the answer adds years the truth doesn't have (e.g. an invented extra degree "PhD MIT 2023")
    if exp_full and set(act_full) - set(exp_full) and len(act_full) > len(exp_full):
        return None, "extra years: leave to the AI judge"

    return None, "not sure: leave to the AI judge"
