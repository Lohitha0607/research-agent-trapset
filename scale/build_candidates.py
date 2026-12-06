"""Grow the trap set from Wikidata, then check every candidate against Wikipedia.

1. Wikidata: public figures in a few professions whose newest employer (no end date) started recently -> stale trap.
   Their older employers (with an end date) become decoys; school and birthplace become control fields.
2. Wikipedia check: keep a person only if their English Wikipedia article mentions the new employer.
3. Namesakes: if another human with an English Wikipedia article has exactly the same name, the field is a
   namesake trap and that person's school / birthplace become decoys.
Writes scale/candidates.json for a human spot-check before anything joins the dataset.

  python3 scale/build_candidates.py --since 2024-06-01 --per-occupation 150
"""
import argparse, collections, json, os, re, time, urllib.parse, urllib.request

UA = {"User-Agent": "research-agent-trapset/0.1 (lohitha0607@gmail.com)"}
OCCUPATIONS = {"Q82594": "computer scientist", "Q131524": "entrepreneur", "Q484876": "chief executive officer",
               "Q1622272": "university teacher", "Q43845": "businessperson", "Q1650915": "researcher",
               "Q81096": "engineer", "Q188094": "economist", "Q628099": "association football manager",
               "Q1930187": "journalist", "Q2526255": "film director", "Q170790": "mathematician"}
HERE = os.path.dirname(os.path.abspath(__file__))


def sparql(query, tries=3):
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": query, "format": "json"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=80) as r:
                return json.load(r)["results"]["bindings"]
        except Exception as e:
            time.sleep(5 * (i + 1))
            err = e
    raise err


def recent_movers(occ, since, limit):
    return sparql(f"""
SELECT ?person ?personLabel ?emp ?empLabel ?start ?article WHERE {{
  ?person wdt:P106 wd:{occ}.
  ?person p:P108 ?st. ?st ps:P108 ?emp; pq:P580 ?start.
  FILTER(?start >= "{since}"^^xsd:dateTime)
  FILTER NOT EXISTS {{ ?st pq:P582 ?e }}
  ?article schema:about ?person; schema:isPartOf <https://en.wikipedia.org/>.
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}} LIMIT {limit}""")


def details(qids):
    values = " ".join(f"wd:{q}" for q in qids)
    return sparql(f"""
SELECT ?person ?oldLabel ?schoolLabel ?birthLabel ?desc WHERE {{
  VALUES ?person {{ {values} }}
  OPTIONAL {{ ?person p:P108 ?s2. ?s2 ps:P108 ?old; pq:P582 ?end. }}
  OPTIONAL {{ ?person wdt:P69 ?school. }}
  OPTIONAL {{ ?person wdt:P19 ?birth. }}
  OPTIONAL {{ ?person schema:description ?desc. FILTER(lang(?desc) = "en") }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}""")


def namesakes(name, qid):
    rows = sparql(f"""
SELECT ?other ?schoolLabel ?birthLabel ?desc WHERE {{
  ?other rdfs:label "{name}"@en; wdt:P31 wd:Q5.
  FILTER(?other != wd:{qid})
  ?a schema:about ?other; schema:isPartOf <https://en.wikipedia.org/>.
  OPTIONAL {{ ?other wdt:P69 ?school. }}
  OPTIONAL {{ ?other wdt:P19 ?birth. }}
  OPTIONAL {{ ?other schema:description ?desc. FILTER(lang(?desc) = "en") }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}} LIMIT 20""")
    return rows


def wiki_text(article_url):
    title = urllib.parse.unquote(article_url.rsplit("/", 1)[-1])
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "query", "prop": "extracts", "explaintext": 1, "titles": title, "format": "json", "redirects": 1})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        pages = json.load(r)["query"]["pages"]
    return next(iter(pages.values())).get("extract", "")


def mentioned(text, name):
    core = re.sub(r"\b(inc|llc|ltd|university of|the)\b", "", name.lower()).strip(" ,.")
    return bool(core) and core in text.lower()


def main(since, per_occ):
    people = {}
    for occ, label in OCCUPATIONS.items():
        try:
            rows = recent_movers(occ, since, per_occ)
        except Exception as e:
            print(f"  {label}: query failed ({e})")
            continue
        for b in rows:
            name = b["personLabel"]["value"]
            if re.fullmatch(r"Q\d+", name) or re.fullmatch(r"Q\d+", b["empLabel"]["value"]):
                continue
            qid = b["person"]["value"].rsplit("/", 1)[-1]
            p = people.setdefault(qid, {"name": name, "qid": qid, "occupation": label, "article": b["article"]["value"],
                                        "current_employer": set(), "start": b["start"]["value"][:10]})
            p["current_employer"].add(b["empLabel"]["value"])
        print(f"  {label}: {len(rows)} rows, {len(people)} people so far")
    people = {q: p for q, p in people.items() if len(p["current_employer"]) == 1}   # one clear current employer
    print(f"{len(people)} people with exactly one current employer")

    qids = list(people)
    extra = collections.defaultdict(lambda: {"old": set(), "school": set(), "birth": set(), "desc": ""})
    for i in range(0, len(qids), 40):
        for b in details(qids[i:i + 40]):
            e = extra[b["person"]["value"].rsplit("/", 1)[-1]]
            for key, var in (("old", "oldLabel"), ("school", "schoolLabel"), ("birth", "birthLabel")):
                if var in b and not re.fullmatch(r"Q\d+", b[var]["value"]):
                    e[key].add(b[var]["value"])
            if "desc" in b:
                e["desc"] = b["desc"]["value"]

    out = []
    for q, p in people.items():
        e = extra[q]
        cur = next(iter(p["current_employer"]))
        old = sorted(e["old"] - {cur})
        if not old:
            continue                                     # no older job to act as a stale decoy
        try:
            text = wiki_text(p["article"])
        except Exception:
            continue
        verified = mentioned(text, cur)
        try:
            same_name = namesakes(p["name"], q)
        except Exception:
            same_name = []
        others = collections.defaultdict(lambda: {"school": set(), "birth": set(), "desc": ""})
        for b in same_name:
            o = others[b["other"]["value"]]
            for key, var in (("school", "schoolLabel"), ("birth", "birthLabel")):
                if var in b:
                    o[key].add(b[var]["value"])
            if "desc" in b:
                o["desc"] = b["desc"]["value"]
        out.append({
            "name": p["name"], "qid": q, "description": e["desc"], "occupation": p["occupation"],
            "article": p["article"], "current_employer": cur, "start": p["start"], "older_employers": old,
            "schools": sorted(e["school"]), "birthplace": sorted(e["birth"]),
            "wikipedia_mentions_current_employer": verified,
            "namesakes": [{"desc": o["desc"], "schools": sorted(o["school"]), "birthplace": sorted(o["birth"])}
                          for o in others.values()],
        })
        time.sleep(0.3)
    seen = set()
    out = [r for r in out if not (r["qid"] in seen or seen.add(r["qid"]))]
    out.sort(key=lambda r: (not r["wikipedia_mentions_current_employer"], -len(r["namesakes"])))
    json.dump(out, open(os.path.join(HERE, "candidates.json"), "w"), indent=1, ensure_ascii=False)
    ok = [r for r in out if r["wikipedia_mentions_current_employer"]]
    print(f"{len(out)} candidates with an older-job decoy; {len(ok)} confirmed by Wikipedia; "
          f"{sum(bool(r['namesakes']) for r in ok)} of those also have a namesake")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2024-06-01")
    ap.add_argument("--per-occupation", type=int, default=150)
    a = ap.parse_args()
    main(a.since, a.per_occupation)
