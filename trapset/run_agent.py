"""Run a web-search research agent on the trap set and save its answers for grade.py.

Uses OpenRouter's web-search plugin (the model searches the live web, then answers). One request per person,
asking for every field at once.

  uv run python trapset/run_agent.py --model openai/gpt-4.1-mini --run 1
"""
import argparse, asyncio, json, os, re

from openai import AsyncOpenAI

PROMPT = """Research this person on the web and fill in each field.

Person: {person}

Fields:
{fields}

Rules:
- Give ONE value per field: the single most likely correct answer, current as of today.
- If you cannot find a field after searching, write exactly NOT_FOUND. Do not guess.
- Reply with JSON only: {{"<field>": {{"value": "...", "source_url": "..."}}, ...}}"""


async def ask(client, model, person, max_results, web=True):
    fields = "\n".join(f"- {f['fieldname']}: {f['description']}" for f in person["fields"])
    resp = await client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": PROMPT.format(person=person["person_info"], fields=fields)}],
        temperature=0,
        extra_body={"plugins": [{"id": "web", "max_results": max_results}]} if web else None,
    )
    text = resp.choices[0].message.content.strip()
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


async def main(model, run, max_results, web):
    data = json.load(open(os.path.join(os.path.dirname(__file__), os.environ.get("TRAPSET", "people_trapset_v0.json"))))
    client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
    sem = asyncio.Semaphore(6)

    async def one(p):
        async with sem:
            for attempt in range(3):
                try:
                    return await ask(client, model, p, max_results, web)
                except Exception as e:
                    if attempt == 2:
                        print(f"  failed for {p['name']}: {str(e)[:120]}")
                        return {}
                    await asyncio.sleep(5 * (attempt + 1))

    results = await asyncio.gather(*(one(p) for p in data["people"]))
    answers = {p["name"]: r for p, r in zip(data["people"], results)}
    out = os.path.join(os.path.dirname(__file__), "runs", f"{os.environ.get('TRAPSET', 'people_trapset_v0.json').split('.')[0].replace('people_trapset_', '')}_{model.replace('/', '_')}{'' if web else '_noweb'}_run{run}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(answers, open(out, "w"), indent=1, ensure_ascii=False)
    print("saved", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--max-results", type=int, default=3)
    ap.add_argument("--no-web", action="store_true", help="baseline: answer from memory, no search")
    a = ap.parse_args()
    asyncio.run(main(a.model, a.run, a.max_results, not a.no_web))
