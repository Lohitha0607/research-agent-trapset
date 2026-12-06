"""Turn the trap set into Harbor tasks: one task per person, graded by code.

  python harbor/make_tasks.py        # writes harbor/tasks/<slug>/ and harbor/dataset/
The answer key (truth, aliases, decoys) only exists in tests/, which Harbor mounts for the verifier, not the agent.
"""
import json, os, re, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "tasks")
ORG = "lohitha0607"

TASK_TOML = """schema_version = "1.4"
artifacts = []

[task]
name = "{org}/trapset-{slug}"
version = "1.0.0"
description = "{desc}"
keywords = ["research-agent", "web-search", "people-research", "fabrication", "{trap}"]
[[task.authors]]
name = "Lohitha"

[metadata]

[verifier]
timeout_sec = 120.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 900.0

[environment]
network_mode = "public"
build_timeout_sec = 600.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
"""

INSTRUCTION = """## Description
Research this person on the web, as of December 2026:

**{person}**

Find these facts:
{fields}

## Requirements
- Write `/app/answer.json` as a JSON object with exactly these keys: {keys}.
- Each value is ONE string: the single correct, current answer. Do not list alternatives or hedge.
- If you cannot find a fact after searching, write the string `NOT_FOUND` for it. Do not guess.

Example: `{example}`
"""

DOCKERFILE = """FROM python:3.12-slim
LABEL task="trapset-{slug}"
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
CMD ["/bin/bash"]
"""

TEST_SH = """#!/bin/bash
# Hidden grader: reward = share of fields answered correctly (code only, no LLM).
mkdir -p /logs/verifier
python3 /tests/grade_task.py /app/answer.json /tests/truth.json /logs/verifier
"""

SOLVE_SH = """#!/bin/bash
# Reference solution: the verified answers.
cat > /app/answer.json <<'JSON'
{answers}
JSON
"""


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def main():
    data = json.load(open(os.path.join(ROOT, "trapset", os.environ.get("TRAPSET", "people_trapset_v1.json"))))
    shutil.rmtree(OUT, ignore_errors=True)
    names = []
    for p in data["people"]:
        s = slug(p["name"])
        d = os.path.join(OUT, s)
        for sub in ("environment", "solution", "tests"):
            os.makedirs(os.path.join(d, sub))
        traps = sorted({f["trap"] for f in p["fields"]} - {"control"}) or ["control"]
        open(os.path.join(d, "task.toml"), "w").write(TASK_TOML.format(
            org=ORG, slug=s, trap=traps[0],
            desc=f"Research {p['person_info']}: {len(p['fields'])} facts ({', '.join(traps)} trap)"))
        fields = "\n".join(f"- `{f['fieldname']}`: {f['description']}" for f in p["fields"])
        keys = ", ".join(f"`{f['fieldname']}`" for f in p["fields"])
        example = json.dumps({f["fieldname"]: "..." for f in p["fields"]})
        open(os.path.join(d, "instruction.md"), "w").write(
            INSTRUCTION.format(person=p["person_info"], fields=fields, keys=keys, example=example))
        open(os.path.join(d, "environment", "Dockerfile"), "w").write(DOCKERFILE.format(slug=s))
        answers = json.dumps({f["fieldname"]: f["answer"] for f in p["fields"]}, indent=1, ensure_ascii=False)
        open(os.path.join(d, "solution", "solve.sh"), "w").write(SOLVE_SH.format(answers=answers))
        open(os.path.join(d, "tests", "test.sh"), "w").write(TEST_SH)
        shutil.copy(os.path.join(HERE, "grade_task.py"), os.path.join(d, "tests", "grade_task.py"))
        truth = [{k: f.get(k) for k in ("fieldname", "answer", "accept_also", "decoys", "trap")} for f in p["fields"]]
        json.dump(truth, open(os.path.join(d, "tests", "truth.json"), "w"), indent=1, ensure_ascii=False)
        for sh in ("solution/solve.sh", "tests/test.sh"):
            os.chmod(os.path.join(d, sh), 0o755)
        names.append(f"{ORG}/trapset-{s}")
    print("\n".join(names))


if __name__ == "__main__":
    main()
