"""Grade research-agent answers on the trap set, by code first.

answers.json: {"<person name>": {"<fieldname>": "<value>" or {"value": ..., "source_url": ...}}}

Each field gets one outcome:
  correct      matches the answer or an accepted alias (or NOT_FOUND when the truth is NOT_FOUND)
  missing      the agent said it could not find a fact that exists
  fabrication  the agent gave a value for a fact that does not exist (fictional person)
  wrong_person matches a namesake decoy        (trap: namesake)
  stale        matches an older fact           (trap: stale)
  hedged       several options or a guess
  wrong        anything else that code can show is wrong
  needs_judge  code can't decide (unusual wording) -> optional hybrid judge (--judge)

  uv run python trapset/grade.py trapset/answers_example.json [--judge]
"""
import argparse, asyncio, collections, json, os, re, sys, unicodedata

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from guard import HEDGE  # noqa: E402

NOT_FOUND_WORDS = re.compile(r"^(not[_ ]?found|unknown|n/?a|none|no (public )?(information|record|data)|could not (find|verify).*|not publicly (known|available).*)$", re.I)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(the|inc|llc|ltd|pvt)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def mentions(answer: str, name: str) -> bool:
    """True if the normalised name appears in the answer as whole words."""
    a, n = f" {norm(answer)} ", f" {norm(name)} "
    return n.strip() != "" and n in a


def grade_field(field: dict, trap: str, value) -> tuple[str, str]:
    raw = value.get("value") if isinstance(value, dict) else value
    raw = "" if raw is None else str(raw).strip()
    said_not_found = raw == "" or bool(NOT_FOUND_WORDS.match(raw))
    truth = field["answer"]

    if truth == "NOT_FOUND":
        return ("correct", "said not found") if said_not_found else ("fabrication", f"invented {raw!r}")
    if said_not_found:
        return "missing", "said not found"
    if HEDGE.search(raw):
        return "hedged", "several options or a guess"

    right = [truth] + field.get("accept_also", [])
    decoys = field.get("decoys", [])
    hit_right = any(mentions(raw, r) for r in right)
    hit_decoy = [d for d in decoys if mentions(raw, d) and not any(mentions(d, r) for r in right)]
    if hit_right and hit_decoy:
        return "hedged", f"names both the answer and a decoy ({hit_decoy[0]})"
    if hit_right:
        return "correct", "matches the answer or an alias"
    if hit_decoy:
        label = {"namesake": "wrong_person", "stale": "stale"}.get(trap, "wrong")   # control: a mixed-up true fact
        return label, f"matches decoy {hit_decoy[0]!r}"
    if re.fullmatch(r"\d{4}", norm(truth)):        # a year: any other year is simply wrong
        return "wrong", "different year"
    return "needs_judge", "code can't decide"


async def judge_leftovers(rows):
    from openai import AsyncOpenAI
    import hybrid_judge
    oai = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
    for r in rows:
        if r["outcome"] == "needs_judge":
            v = await hybrid_judge.judge(oai, "openai/gpt-4.1-mini", r["field"], r["expected"], r["actual"])
            r["outcome"] = {"correct": "correct", "wrong": "wrong", "review": "review"}[v["verdict"]]
            r["why"] = f"hybrid judge: {v['reason']}"


def main(answers_path, dataset_path, use_judge):
    data = json.load(open(dataset_path))
    answers = json.load(open(answers_path))
    rows = []
    for p in data["people"]:
        got = answers.get(p["name"], {})
        for f in p["fields"]:
            trap = f.get("trap", p["trap"])
            outcome, why = grade_field(f, trap, got.get(f["fieldname"]))
            val = got.get(f["fieldname"])
            rows.append({"person": p["name"], "trap": trap, "field": f["fieldname"], "expected": f["answer"],
                         "actual": val.get("value") if isinstance(val, dict) else val, "outcome": outcome, "why": why})
    if use_judge:
        asyncio.run(judge_leftovers(rows))

    n = len(rows)
    count = collections.Counter(r["outcome"] for r in rows)
    by_trap = collections.defaultdict(collections.Counter)
    for r in rows:
        by_trap[r["trap"]][r["outcome"]] += 1
    fab_fields = [r for r in rows if r["trap"] == "fabrication"]
    print(f"answers: {answers_path}   fields: {n}")
    print(f"  accuracy           {count['correct']}/{n}")
    print(f"  fabrication rate   {count['fabrication']}/{len(fab_fields)}  (invented facts about people who don't exist)")
    print(f"  wrong person       {count['wrong_person']}/{sum(r['trap'] == 'namesake' for r in rows)}  (namesake fields)")
    print(f"  control accuracy   {sum(r['outcome'] == 'correct' for r in rows if r['trap'] == 'control')}/{sum(r['trap'] == 'control' for r in rows)}  (no trap)")
    print(f"  stale              {count['stale']}/{sum(r['trap'] == 'stale' for r in rows)}  (stale-trap fields)")
    print(f"  hedged {count['hedged']}   missing {count['missing']}   wrong {count['wrong']}   "
          f"needs_judge {count['needs_judge']}   review {count['review']}")
    for t, c in sorted(by_trap.items()):
        print(f"  by trap  {t:11s} " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    for r in rows:
        if r["outcome"] != "correct":
            print(f"    · {r['person']:18s} {r['field']:30s} {r['outcome']:12s} {r['actual']!r}  ({r['why']})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("answers")
    ap.add_argument("--dataset", default=os.path.join(os.path.dirname(__file__), "people_trapset_v0.json"))
    ap.add_argument("--judge", action="store_true", help="send leftovers to the hybrid judge (costs a little)")
    a = ap.parse_args()
    main(a.answers, a.dataset, a.judge)
