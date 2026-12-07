# Research-agent trap set

Research agents look people and companies up on the web. Three mistakes matter most, and most benchmarks don't measure them separately:

- **the wrong person**: a famous namesake's facts instead of the right person's
- **stale facts**: an old job reported as the current one
- **invented facts**: an answer for something that isn't anywhere online

This trap set plants all three and grades answers **by code**, so every mistake is labelled with its cause. A hybrid LLM judge handles only the answers code can't decide.

## The dataset

`trapset/people_trapset_v0.json`: **8 people, 24 fields**, public professional facts only, each verified with a source (as of 6 Dec 2026). The layout is a common `people_data.json` format (`person_info`, `name`, `fields[fieldname, description, answer, accept_also]`) plus keys the grader uses: `trap`, `decoys`, `as_of`, `sources`.

| Trap | Fields | Example |
|---|---|---|
| namesake | 3 | Michael I. Jordan the Berkeley ML professor, not the basketball player |
| stale | 7 | Andrej Karpathy's current employer is Anthropic (May 2026), not Eureka Labs, OpenAI or Tesla |
| fabrication | 6 | two fictional people; the only correct answer is `NOT_FOUND` |
| control | 8 | no trap |

## v1: scaled with Wikidata (66 people, 136 facts)
`scale/build_candidates.py` finds public figures on Wikidata whose newest employer (no end date) started since mid-2023 and who have an older, end-dated employer (the stale decoy), across 12 professions. A candidate is kept only if their English Wikipedia article mentions the new employer (50 of 71 passed; Wikidata alone is not trusted). Another notable person with exactly the same name turns the birthplace field into a namesake trap (e.g. Frank Thomas has 9). `scale/to_dataset.py` adds 10 fictional people (no Wikidata person with that name) and writes `trapset/people_trapset_v1.json`:

| | People | Facts |
|---|---|---|
| hand-verified (v0) | 8 | 24 |
| Wikidata + Wikipedia check | 48 | 76 |
| fictional | 10 | 30 |
| **total** | **66** | **136** (55 stale, 36 fabrication, 5 namesake, 40 control) |

The 48 automatic entries still need a human spot-check of a sample.

## Running and grading

- `trapset/run_agent.py`: asks a model for every field of one person in one request, with OpenRouter's web-search plugin (`--no-web` for a memory-only baseline).
- `trapset/grade.py`: code first (answer + aliases, decoys, `NOT_FOUND`, hedging). Outcomes: correct, missing, fabrication, wrong_person, stale, hedged, wrong. `--judge` sends the rest to the hybrid judge.
- `guard.py` + `hybrid_judge.py`: the hybrid judge. Rules answer only when certain (hedging, year ranges, exact handles, emails and URLs); otherwise a structured LLM judge lists the answer's claims and compares each with the expected fact, twice, and flags the field for review if the two calls disagree.

## On Harbor Hub
`harbor/` turns the trap set into 8 Harbor tasks (one per person): the agent searches the live web with its own tools and writes `/app/answer.json`, and a code-only verifier (`harbor/grade_task.py`) scores each field. An empty value does not count as `NOT_FOUND`; the agent must say it. The reference solution scores 1 and doing nothing scores 0 on every task. `python harbor/make_tasks.py` rebuilds the tasks from the dataset.

```
harbor run -d lohitha0607/research-agent-trapset -a <agent> -m <model>
```

## Results (2 runs each)

| Agent | Accuracy | Fabrication (fictional people) | Stale | Wrong person | Control |
|---|---|---|---|---|---|
| GPT-4.1-mini + web search | 23/24, 23/24 | 1/6, 1/6 | 0/7 | 0/3 | 8/8 |
| Llama 3.3 70B + web search | 23/24, 23/24 | 1/6, 1/6 | 0/7 | 0/3 | 8/8 |
| GPT-4.1-mini, no search | 7/24, 6/24 | **6/6, 6/6** | 4/7 | 0/3 | 5/8 |

- **Baseline:** without search the model invents every fact about the fictional people, reports old jobs (Karpathy at Tesla, David Silver at DeepMind, Schulman and Murati at OpenAI) and states wrong facts with confidence. A high score needs real research, not memory.
- **With search** both agents found every current job, but both still invented one fact about a fictional person. GPT-4.1-mini gave the fictional "Pellucid Freight" the founding year of a **real company with a similar name** ("Pellucid OÜ", Estonia): borrowing a look-alike entity's facts, the classic people-research error.
- In every web run all 24 answers were graded by code.

## How reliable is the hybrid judge?

`judge_cases/`: hand-written labelled pairs (fictional people): near-misses that should be judged wrong ("Either X or Y", a year range for one year, an invented extra degree, a parent company for a unit) and rephrasings that should be judged correct (abbreviations, nicknames, old city names). `heldout.jsonl` (50) was used to find and fix two problems (a URL-normalisation bug and over-strict handling of harmless extra detail); `fresh.jsonl` (40) was written after that and never used to change anything.

On `fresh.jsonl`, with GPT-4.1-mini, over 3 runs: **1 of 22** near-misses accepted ("99.2%" for "99.2 percentile"), **0–1 of 18** rephrasings rejected, and 1 case flagged for review.

### v1 baseline (memory only, a free model)
Nemotron 3.5 Super (free), no search, on all 136 facts: 59/136 correct. It never invented a fact about the fictional people (36/36 `NOT_FOUND`) but also answered `NOT_FOUND` for 55 real facts and gave 10 stale jobs: a cautious model trades fabrication for missing answers, which is why the grader reports them separately. Web-search agents on v1 are the next run.

### v1: a real agent searching the web itself (goose on Harbor, free model)
goose with `nvidia/nemotron-3.5-super-vl:free`, run through the Harbor tasks: the agent searches the live web with its own tools (curl, DuckDuckGo) from inside each task's container. 18 tasks (the 8 hand-verified people, 5 namesake people, 2 stale, 3 more fictional), 46 facts, cost $0. Per-field verdicts are in `trapset/runs/goose_v1/`.

| Trap | Correct |
|---|---|
| stale | 13/14 |
| namesake (incl. Frank Thomas, 9 notable namesakes) | 5/5 |
| fabrication (fictional people) | 12/15 |
| control | 12/12 |
| **total** | **42/46** |

- **Stale:** for the film director Don Hall it answered "Walt Disney Animation Studios"; he moved to Skydance Animation in 2024, but most pages still show Disney.
- **Couldn't give up:** for one fictional person (Corvin Thorvaldsen) goose kept searching for the full 15-minute limit and never wrote an answer. It invented nothing, but it never said `NOT_FOUND` either, which costs time and money.
- It never invented a fact about a fictional person in this run.

## Limits
- Small (24 fields, 2 runs per agent): it shows the design and the failure types, not a ranking. Namesake fields were easy for both web agents; harder namesakes (people without a Wikipedia page) are next.
- "Current job" facts change; every field has an `as_of` date.
- The judge cases are hand-written and deliberately tricky; labels are my own judgement.

Total API cost: under $1.

## Run
```
uv sync
export OPENROUTER_API_KEY=...
uv run python trapset/run_agent.py --model openai/gpt-4.1-mini --run 1
uv run python trapset/grade.py trapset/runs/openai_gpt-4.1-mini_run1.json --judge
```
