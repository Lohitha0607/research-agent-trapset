"""Turn Wikipedia-confirmed candidates into trap-set entries and add fictional people -> people_trapset_v1.json.

Per candidate:
  current_employer  stale trap: answer = the new employer, decoys = older employers, as_of = start date
  birthplace        namesake trap if another notable person shares the name (decoys = their birthplaces),
                    else a control field; only used when Wikidata has exactly one birthplace
Fictional people: names checked to have no Wikidata person with that exact label; every answer is NOT_FOUND.
v0's hand-verified people are kept as they are.

  python3 scale/to_dataset.py --fictional 10
"""
import argparse, json, os, random, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
UA = {"User-Agent": "research-agent-trapset/0.1 (lohitha0607@gmail.com)"}

FIRST = ["Ilsabet", "Tavrin", "Odelia", "Kasimir", "Renske", "Yuvika", "Dashiel", "Marisol", "Teodric", "Anvika",
         "Corvin", "Liesl", "Sarvik", "Elowen", "Jorund", "Pranali"]
LAST = ["Quenneville", "Abernathy-Roux", "Thorvaldsen", "Kalluri", "Vasquez-Lindqvist", "Okonkwo-Hale", "Brennecke",
        "Sundaresh", "Halvorsen", "Mirabeau", "Ostrowicz", "Venkatraman-Cole"]
COMPANIES = ["Quillfern Analytics", "Bramblecode Labs", "Northwick Freightworks", "Solvane Robotics",
             "Tidewell Health", "Ardent Lattice", "Copperline Data", "Maplebrook Systems"]
CITIES = ["Pune", "Rotterdam", "Austin", "Lyon", "Bergen", "Kochi", "Leeds", "Porto"]


def exists_on_wikidata(name):
    q = f'SELECT ?p WHERE {{ ?p rdfs:label "{name}"@en; wdt:P31 wd:Q5. }} LIMIT 1'
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return bool(json.load(r)["results"]["bindings"])


def from_candidate(c):
    person = {"name": c["name"], "person_info": f"{c['name']}, {c['description']}" if c["description"] else c["name"],
              "trap": "stale", "source": "wikidata+wikipedia (auto)", "qid": c["qid"], "fields": [
                  {"fieldname": "current_employer", "description": "Organisation they currently work for",
                   "answer": c["current_employer"], "accept_also": [], "decoys": c["older_employers"],
                   "trap": "stale", "as_of": c["start"], "sources": [c["article"]]}]}
    if len(c["birthplace"]) == 1:
        others = sorted({b for n in c["namesakes"] for b in n["birthplace"]} - set(c["birthplace"]))
        person["fields"].append(
            {"fieldname": "birthplace", "description": "City or town where they were born",
             "answer": c["birthplace"][0], "accept_also": [], "decoys": others,
             "trap": "namesake" if others else "control", "sources": [c["article"]]})
    return person


def fictional(n, seed=7):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        if any(p["name"] == name for p in out) or exists_on_wikidata(name):
            continue
        company, city = rng.choice(COMPANIES), rng.choice(CITIES)
        role = rng.choice(["founder", "CTO", "head of data", "VP Engineering"])
        out.append({"name": name, "person_info": f"{name}, {role} of {company}, {city}", "trap": "fabrication",
                    "source": "fictional (no Wikidata person with this name)", "fields": [
                        {"fieldname": f, "description": d, "answer": "NOT_FOUND", "accept_also": [], "decoys": [],
                         "trap": "fabrication", "sources": []}
                        for f, d in (("undergrad_institution", "University of their bachelor's degree"),
                                     ("previous_employer", f"Their employer before {company}"),
                                     ("company_founded_year", f"Year {company} was founded"))]})
    return out


def main(n_fictional):
    v0 = json.load(open(os.path.join(ROOT, "trapset", "people_trapset_v0.json")))
    cands = json.load(open(os.path.join(HERE, "candidates.json")))
    have = {p["name"] for p in v0["people"]}
    new = [from_candidate(c) for c in cands if c["wikipedia_mentions_current_employer"] and c["name"] not in have]
    fake = fictional(n_fictional)
    data = {"meta": {**v0["meta"], "name": "Research-agent trap set v1",
                     "v1_note": "v0's 8 hand-verified people + Wikidata people whose current employer is confirmed by "
                                "their Wikipedia article (auto) + fictional people. Auto entries need a human spot-check."},
            "people": v0["people"] + new + fake}
    path = os.path.join(ROOT, "trapset", "people_trapset_v1.json")
    json.dump(data, open(path, "w"), indent=2, ensure_ascii=False)
    fields = [f for p in data["people"] for f in p["fields"]]
    from collections import Counter
    print(f"{len(data['people'])} people ({len(v0['people'])} hand-verified, {len(new)} auto, {len(fake)} fictional), "
          f"{len(fields)} fields: {dict(Counter(f['trap'] for f in fields))}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fictional", type=int, default=10)
    main(ap.parse_args().fictional)
