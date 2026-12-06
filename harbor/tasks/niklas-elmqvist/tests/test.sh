#!/bin/bash
# Hidden grader: reward = share of fields answered correctly (code only, no LLM).
mkdir -p /logs/verifier
python3 /tests/grade_task.py /app/answer.json /tests/truth.json /logs/verifier
