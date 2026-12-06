# lohitha0607/research-agent-trapset

Can a web research agent avoid the three mistakes that matter most when it looks people up?

- **the wrong person**: a famous namesake's facts instead of the right person's
- **stale facts**: an old job reported as the current one
- **invented facts**: an answer for someone who doesn't exist online

8 tasks, one per person, 24 facts in total, public professional facts only, each verified with a source (as of December 2026). The agent searches the live web with its own tools and writes `/app/answer.json`; it must write `NOT_FOUND` when a fact can't be found.

| Trap | Tasks |
|---|---|
| namesake | Michael I. Jordan (the Berkeley professor), Chris Evans (the UK presenter) |
| stale job | Andrej Karpathy, David Silver, John Schulman, Mira Murati |
| fabrication | two fictional people: the only correct answer for every field is `NOT_FOUND` |

**Grading is code only** (no LLM): each field is correct, missing, fabrication, wrong_person, stale, hedged or wrong (see `/logs/verifier/details.json`); the reward is the share of fields correct. Validity: the reference solution scores 1 and doing nothing scores 0 on every task.

"Current job" facts change over time; the task text says "as of December 2026".

Code, results and the hybrid LLM judge: https://github.com/Lohitha0607/research-agent-trapset

```
harbor run -d lohitha0607/research-agent-trapset -a <agent> -m <model>
```
