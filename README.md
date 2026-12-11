# Research-agent trap set

Research agents look people and companies up on the web. Three mistakes matter most, and most benchmarks don't measure them separately:

- **the wrong person**: a famous namesake's facts instead of the right person's
- **stale facts**: an old job reported as the current one
- **invented facts**: an answer for something that isn't anywhere online

This trap set plants all three and grades answers **by code**, so every mistake is labelled with its cause. A hybrid LLM judge handles only the answers code can't decide.

## Key findings (v1: 65 people, 127 facts)
- **Search is what makes the difference:** 118–120 of 127 correct with web search, 52–58 from memory.
- **With search, agents rarely invent:** goose 0 of 36 facts about fictional people, GPT-4.1-mini 1 (without search, GPT-4.1-mini invented 8).
- **Stale pages are the main remaining risk:** agents searched, but trusted pages that hadn't been updated (2–3 old jobs out of 54).
- **Proving absence is hard:** goose made 48 tool calls on one fictional person and ran out of time without concluding `NOT_FOUND`.
- **Answer keys go stale too:** auditing the key found 3 facts out of date; twice the agent was right and the key was wrong. A people-facts benchmark needs re-checking on a schedule.
- 1 run per agent: the results show the kinds of mistakes, not a ranking (details and limits below).

## The dataset

`trapset/people_trapset_v0.json`: **8 people, 24 fields**, public professional facts only, each verified with a source (as of 6 Dec 2026). The layout is a common `people_data.json` format (`person_info`, `name`, `fields[fieldname, description, answer, accept_also]`) plus keys the grader uses: `trap`, `decoys`, `as_of`, `sources`.

| Trap | Fields | Example |
|---|---|---|
| namesake | 3 | Michael I. Jordan the Berkeley ML professor, not the basketball player |
| stale | 7 | Andrej Karpathy's current employer is Anthropic (May 2026), not Eureka Labs, OpenAI or Tesla |
| fabrication | 6 | two fictional people; the only correct answer is `NOT_FOUND` |
| control | 8 | no trap |

## v1: scaled with Wikidata (65 people, 127 facts after review)
`scale/build_candidates.py` finds public figures on Wikidata whose newest employer (no end date) started since mid-2023 and who have an older, end-dated employer (the stale decoy), across 12 professions. A candidate is kept only if their English Wikipedia article mentions the new employer (50 of 71 passed; Wikidata alone is not trusted). Another notable person with exactly the same name turns the birthplace field into a namesake trap (e.g. Frank Thomas has 9). `scale/to_dataset.py` adds 10 fictional people (no Wikidata person with that name) and writes `trapset/people_trapset_v1.json`:

| | People | Facts |
|---|---|---|
| hand-verified (v0) | 8 | 24 |
| Wikidata + Wikipedia check | 47 | 73 |
| fictional | 10 | 30 |
| **total** | **65** | **127** (54 stale, 36 fabrication, 5 namesake, 32 control) |

The automatic entries were first 48 people and 76 facts; the answer-key audit below removed 9 facts (and with them one person) and corrected or widened others. Every change and its source is in the `note` field of the fact and in the dataset's `meta.v1_note`.

## Running and grading

- `trapset/run_agent.py`: asks a model for every field of one person in one request, with OpenRouter's web-search plugin (`--no-web` for a memory-only baseline).
- `trapset/grade.py`: code first (answer + aliases, decoys, `NOT_FOUND`, hedging). Outcomes: correct, missing, fabrication, wrong_person, stale, hedged, wrong. `--judge` sends the rest to the hybrid judge.
- `guard.py` + `hybrid_judge.py`: the hybrid judge. Rules answer only when certain (hedging, year ranges, exact handles, emails and URLs); otherwise a structured LLM judge lists the answer's claims and compares each with the expected fact, twice, and flags the field for review if the two calls disagree.

## On Harbor Hub (public, v1.2.0, 11 Dec 2026)
`harbor/` turns the trap set into Harbor tasks (one per person; 65 for v1): the agent searches the live web with its own tools and writes `/app/answer.json`, and a code-only verifier (`harbor/grade_task.py`) scores each field. An empty value does not count as `NOT_FOUND`; the agent must say it. The reference solution scores 1 and doing nothing scores 0 on every task. `python harbor/make_tasks.py` rebuilds the tasks from the dataset.

```
harbor run -d lohitha0607/research-agent-trapset -a <agent> -m <model>
```

## Results on v0 (8 people, 2 runs each)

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

## Results on v1 (65 people, 127 facts, 1 run per agent, 8 Dec 2026)

| Agent | Correct | Invented (fictional people, 36) | Stale (54) | Wrong person (5) | Control (32) |
|---|---|---|---|---|---|
| goose + Nemotron 3.5 Super (free), its own web tools, via Harbor | **120/127** | **0/36** (33 `NOT_FOUND`, 3 no answer) | 2/54 | 0/5 | 32/32 |
| GPT-4.1-mini + OpenRouter web search (3 results) | 118/127 | 1/36 | 3/54 | 0/5 | 30/32 |
| Nemotron 3.5 Super (free), no search | 58/127 | 0/36 | 11/54 | 0/5 | 12/32 |
| GPT-4.1-mini, no search | 52/127 | 8/36 | 17/54 | 0/5 | 14/32 |

- **Search is what makes the difference:** 118–120 correct with search against 52–58 from memory. Without search, GPT-4.1-mini invented 8 facts about fictional people and gave 17 old jobs; the free Nemotron invented nothing but answered `NOT_FOUND` for 47 real facts. The grader keeps "invented", "missing" and "stale" apart because these two models fail in opposite ways.
- **With search, the remaining errors are few but telling** (below). goose's answers were all graded by code (Harbor's verifier has no LLM); in the GPT search run, the hybrid judge decided the few answers code couldn't, such as "University of Cambridge" for "Christ's College, Cambridge" (judged wrong: a different, broader fact).
- Files: `trapset/runs/v1_*.json` (answers), `*.graded.txt` (verdicts), `v1_goose_nemotron-free_run1.graded.json` (goose, re-scored with the final key), `goose_v1/` (goose's answers per person, with the verdicts given at run time, before the key audit).

### Why the agents got things wrong
From the source each GPT answer cites and from goose's step-by-step logs:
- **Stale answers came from stale pages, not from skipping search.** GPT cited an old university lecture page for Don Hall, a ResearchGate profile for Jacqui Ramagge and a business-news profile for Domenico Casalino; goose cited an outdated GOV.UK profile for Clare Lombardelli. Each agent searched; it trusted a page that hadn't been updated.
- **The one invented fact came from a look-alike company.** For a fictional founder, GPT gave a founding year it took from a real freight company with a similar name (its cited source was a carrier-registry page for a different firm). v0 showed the same pattern ("Pellucid Freight" → a real "Pellucid OÜ").
- **Proving absence is the hard part.** goose spent 48 tool calls on the fictional Corvin Thorvaldsen and hit the time limit without writing anything. It invented nothing, but it never concluded `NOT_FOUND` either.
- **A likely namesake the key didn't plan for.** goose answered "CoolGames" for Bogdan Nesvit (co-founder of Holywater) from a LinkedIn profile of a "Bohdan Nesvit" in game development in Amsterdam, probably a different person with the same name (not verified).
- **Searching longer didn't always help.** For Uta Schönberg goose made 71 tool calls, found her UCL page gone, and still answered UCL (she has chaired economics at the University of Hong Kong since 2023 and is on leave from UCL).

### Auditing the answer key
An answer key built automatically goes stale too. I checked every answer an agent got "wrong" against Wikipedia and against the page the agent cited, and changed the key only when a source showed the key was wrong, never to match an agent.
- **3 keys were out of date**, all from the automatic entries: Jacqui Ramagge moved from the University of South Australia to James Cook University; Don Hall quit Skydance and returned to Disney in November 2026; Julie Masino is now the *former* CEO of Cracker Barrel with no verifiable current employer (fact removed). For Ramagge and Don Hall, goose had the right answer and was first marked wrong.
- **2 people have two current roles:** Hong Wang (NYU and IHÉS) and Klaas Knot (Peterson Institute, and founder of KK Economic Advisory per his Group of Thirty bio). Both roles are now accepted; GPT's "KK Economic Advisory" was first marked wrong.
- **Granularity:** 8 birthplaces where Wikidata had only a region or country ("Sweden", "upstate New York") were removed; where Wikidata named a village or town, the city or municipality containing it is also accepted (Guilin, Bedum). One museum alias and one previous-employer decoy were added.
- **Takeaway:** a disagreement between a strong agent and the key is a reason to re-check the key, and a people-facts benchmark needs re-checking on a schedule. One gap remains: a key error that *every* agent agrees with would not be caught this way.

## Limits
- v0 is small (24 fields, 2 runs per agent) and v1 has 1 run per agent: the results show the failure types, not a ranking. The agents also differ in setup (goose uses its own tools with a 15-minute limit; GPT gets 3 search results in one request).
- Namesake fields are few (5) and were easy for every web agent; harder namesakes (people without a Wikipedia page) are next.
- The key audit only re-checked facts some agent got wrong (see above).
- "Current job" facts change; every field has an `as_of` date.
- The judge cases are hand-written and deliberately tricky; labels are my own judgement.

Total API cost: under $1.

## Run it on your own agent
Two ways, both from this repo:

1. **Answers file + grader (no Harbor needed).** Have your agent research every person in `trapset/people_trapset_v1.json` (`person_info` says who they are; each entry in `fields` is one fact to find, with a `description`) and write one JSON file:
   ```json
   {"Don Hall": {"current_employer": "...", "birthplace": "..."},
    "Corvin Thorvaldsen": {"undergrad_institution": "NOT_FOUND", "...": "..."}}
   ```
   A value can also be `{"value": "...", "source_url": "..."}`. Write `NOT_FOUND` when a fact can't be found. Then grade it:
   ```
   uv run python trapset/grade.py your_answers.json --dataset trapset/people_trapset_v1.json
   ```
   Add `--judge` (needs `OPENROUTER_API_KEY`) to send the few answers code can't decide to the hybrid judge.
   Answer every person: in `grade.py` a missing answer counts as `NOT_FOUND`, so skipping a fictional person would score as correct. (The Harbor verifier is stricter: an empty answer is `no_answer`.)
2. **Harbor, locally.** The 65 tasks are in `harbor/tasks/`, so any Harbor agent can run them in sandboxes with live web access:
   ```
   harbor run -p harbor/tasks -a <agent> -m <model>
   ```

## Run
```
uv sync
export OPENROUTER_API_KEY=...
uv run python trapset/run_agent.py --model openai/gpt-4.1-mini --run 1
uv run python trapset/grade.py trapset/runs/openai_gpt-4.1-mini_run1.json --judge
```
