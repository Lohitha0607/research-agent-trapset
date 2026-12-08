# lohitha0607/research-agent-trapset

Can a web research agent avoid the three mistakes that matter most when it looks people up?

- **the wrong person**: a famous namesake's facts instead of the right person's
- **stale facts**: an old job reported as the current one
- **invented facts**: an answer for someone who doesn't exist online

65 tasks, one per person, 127 facts in total, public professional facts only. 8 people were verified by hand; 47 come from Wikidata (a recent job change with an end-dated older job) and were kept only if their English Wikipedia article confirms the current employer, then audited against Wikipedia after the first agent runs (out-of-date keys fixed, region-level birthplaces removed); 10 are fictional (no Wikidata person with that name). As of December 2026. The agent searches the live web with its own tools and writes `/app/answer.json`; it must write `NOT_FOUND` when a fact can't be found.

| Trap | Tasks |
|---|---|
| namesake | 5 facts, e.g. Michael I. Jordan (the Berkeley professor), Frank Thomas (9 notable namesakes) |
| stale job | 55 facts, e.g. Andrej Karpathy, David Silver, Håkan Samuelsson (Volvo Cars), Pablo Isla (Nestlé) |
| fabrication | 12 fictional people (36 facts): the only correct answer is `NOT_FOUND` |

**Grading is code only** (no LLM): each field is correct, missing, fabrication, wrong_person, stale, hedged or wrong (see `/logs/verifier/details.json`); the reward is the share of fields correct. Validity: the reference solution scores 1 and doing nothing scores 0 on every task.

"Current job" facts change over time; the task text says "as of December 2026".

Code, results and the hybrid LLM judge: https://github.com/Lohitha0607/research-agent-trapset

```
harbor run -d lohitha0607/research-agent-trapset -a <agent> -m <model>
```
