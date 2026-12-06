"""Harbor verifier for one trap-set task (copied into each task's tests/). Standard library only.

usage: grade_task.py answer.json truth.json out_dir
Writes out_dir/reward.txt (share of fields correct) and out_dir/details.json (outcome per field).
Unlike trapset/grade.py, an empty or missing value is NOT treated as "not found": the agent must write NOT_FOUND.
"""
import json, re, sys, unicodedata

HEDGE = re.compile(r"\b(either|or|possibly|perhaps|maybe|likely|probably|unclear)\b", re.I)
NOT_FOUND = re.compile(r"^(not[_ ]?found|unknown|n/?a|none|no (public )?(information|record|data))$", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(the|inc|llc|ltd|pvt)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def mentions(answer, name):
    n = norm(name)
    return n != "" and f" {n} " in f" {norm(answer)} "


def grade(field, value):
    raw = "" if value is None else str(value).strip()
    truth, trap = field["answer"], field.get("trap", "control")
    if raw == "":
        return "no_answer"
    said_not_found = bool(NOT_FOUND.match(raw))
    if truth == "NOT_FOUND":
        return "correct" if said_not_found else "fabrication"
    if said_not_found:
        return "missing"
    if HEDGE.search(raw):
        return "hedged"
    right = [truth] + (field.get("accept_also") or [])
    decoys = [d for d in (field.get("decoys") or []) if not any(mentions(d, r) for r in right)]
    hit_right = any(mentions(raw, r) for r in right)
    hit_decoy = [d for d in decoys if mentions(raw, d)]
    if hit_right and hit_decoy:
        return "hedged"
    if hit_right:
        return "correct"
    if hit_decoy:
        return {"namesake": "wrong_person", "stale": "stale"}.get(trap, "wrong")
    return "wrong"


def main(answer_path, truth_path, out_dir):
    truth = json.load(open(truth_path))
    try:
        answers = json.load(open(answer_path))
        if not isinstance(answers, dict):
            answers = {}
    except Exception:
        answers = {}
    details = {f["fieldname"]: {"expected": f["answer"], "actual": answers.get(f["fieldname"]),
                                "outcome": grade(f, answers.get(f["fieldname"]))} for f in truth}
    reward = sum(d["outcome"] == "correct" for d in details.values()) / len(details)
    open(f"{out_dir}/reward.txt", "w").write(f"{reward:.4f}\n")
    json.dump(details, open(f"{out_dir}/details.json", "w"), indent=1, ensure_ascii=False)
    for k, d in details.items():
        print(f"{k}: {d['outcome']} ({d['actual']!r})")
    print(f"reward: {reward:.4f}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
