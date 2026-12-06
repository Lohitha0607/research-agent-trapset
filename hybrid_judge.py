"""A hybrid judge for checking researched facts against verified answers.

Layer 1: plain-code rules (guard.py) decide the cases they can be certain about.
Layer 2: a structured LLM judge: list the answer's claims, compare each with the expected fact, then decide.
Layer 3: the LLM judge runs twice; if the two verdicts disagree, the field is flagged "review" instead of guessed.
"""
import asyncio
import json

from guard import check

STRUCTURED_PROMPT = """You grade one researched fact against a verified answer. Work step by step and reply with JSON only.

Steps:
1. "claims": list every distinct factual claim in Actual (an organisation, person, place, year, number, title...).
2. "hedged": true if Actual offers alternatives or a guess instead of committing to one fact.
3. "same_fact": true if Actual's main claim is the SAME real-world fact as Expected.
   - Same fact: wording, format or legal suffix differences ("Acme Corp." = "Acme"); standard abbreviations of
     the same thing ("UCLA", "VP Eng" = "Vice President of Engineering"); common nicknames ("Bill" = "William");
     old and new names of one city ("Bombay" = "Mumbai"); "Batch of 2016" = "2016".
   - Not the same fact: a parent or sibling organisation instead of the specific unit; a university system instead
     of the campus; a region instead of the city; a different business that shares part of the name; a different
     person with a similar name; a different level (bachelor's vs master's, Staff vs Senior); a missing key part
     of a title; different amounts, currencies, ranks or years.
4. "contradicting_extra": list ONLY claims in Actual that compete with Expected for the same slot, i.e. claims
   that would make the answer wrong if Expected is the full truth: a second value for the same field (another
   degree in an education summary, another employer for "previous employer", another year). Extra detail ABOUT
   the expected fact is NOT listed: a legal name in brackets, who led a funding round, a valuation, a former title,
   other office locations, a founding city. When unsure, do not list it.
5. "verdict": "correct" only if same_fact is true, hedged is false and contradicting_extra is empty; else "wrong".

Expected may list accepted variants separated by " | "; matching any variant counts.
Reply as: {"claims": [...], "hedged": bool, "same_fact": bool, "contradicting_extra": [...], "verdict": "correct"|"wrong", "reason": "..."}"""


async def _llm_once(oai, model, field, expected, actual, temperature):
    resp = await oai.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": STRUCTURED_PROMPT},
                  {"role": "user", "content": f"Field: {field}\nExpected: {expected}\nActual: {actual}"}],
        temperature=temperature, max_tokens=600)
    raw = resp.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
    out = json.loads(raw)
    if out.get("verdict") not in ("correct", "wrong"):
        raise ValueError(f"bad verdict: {out.get('verdict')!r}")
    return out


async def judge(oai, model, field, expected, actual):
    """Return {"verdict": correct|wrong|review, "source": rule|llm|llm-disagree, "reason": ...}."""
    verdict, why = check(field, expected, actual)
    if verdict:
        return {"verdict": verdict, "source": "rule", "reason": why}
    a, b = await asyncio.gather(_llm_once(oai, model, field, expected, actual, 0.0),
                                _llm_once(oai, model, field, expected, actual, 0.7))
    if a["verdict"] != b["verdict"]:
        return {"verdict": "review", "source": "llm-disagree", "reason": f"{a['reason']} || {b['reason']}"}
    return {"verdict": a["verdict"], "source": "llm", "reason": a["reason"]}
