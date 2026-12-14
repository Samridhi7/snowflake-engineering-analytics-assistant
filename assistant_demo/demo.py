"""Synthetic fixture loading and a credential-free, deterministic preview."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNT_QUESTION = "How many Orders pipeline runs ultimately failed?"
RUNBOOK_QUESTION = "What should I check first when the Orders pipeline fails?"
COMBINED_QUESTION = (
    "How many Orders pipeline runs ultimately failed, "
    "and what does the runbook say to check first?"
)
OWNER_QUESTION = "Which team owns Orders, and how many Orders runs ultimately failed?"
AMBIGUOUS_QUESTION = "How many failures did we have?"
QUESTIONS = (COMBINED_QUESTION, COUNT_QUESTION, RUNBOOK_QUESTION, OWNER_QUESTION,
             AMBIGUOUS_QUESTION)

REFERENCE_COUNT = """
WITH latest AS (
    SELECT pipeline_id, status, is_final,
           ROW_NUMBER() OVER (PARTITION BY run_id ORDER BY attempt_no DESC) AS position
    FROM pipeline_attempts
)
SELECT COUNT(*)
FROM latest JOIN pipelines USING (pipeline_id)
WHERE latest.position = 1 AND latest.is_final
  AND latest.status = 'FAILED' AND pipelines.pipeline_name = 'Orders'
"""
REFERENCE_OWNER = "SELECT owner_team FROM pipelines WHERE pipeline_name = 'Orders'"


def fixture():
    return json.loads((ROOT / "data/demo.json").read_text(encoding="utf-8"))


def demo_metrics():
    data = fixture()
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript("""
            CREATE TABLE pipelines (pipeline_id TEXT, pipeline_name TEXT, owner_team TEXT);
            CREATE TABLE pipeline_attempts (
                run_id INTEGER, pipeline_id TEXT, attempt_no INTEGER, status TEXT,
                is_final INTEGER, finished_at TEXT, duration_seconds INTEGER
            );
        """)
        connection.executemany("INSERT INTO pipelines VALUES (?, ?, ?)", data["pipelines"])
        connection.executemany(
            "INSERT INTO pipeline_attempts VALUES (?, ?, ?, ?, ?, ?, ?)", data["attempts"]
        )
        failed_runs = connection.execute(REFERENCE_COUNT).fetchone()[0]
        owner = connection.execute(REFERENCE_OWNER).fetchone()[0]
    return failed_runs, owner


def offline_answer(question):
    """Return examples for the five demo questions using local synthetic records."""
    question = question.strip().casefold()
    failed_runs, owner = demo_metrics()
    doc_id, _, title, excerpt = fixture()["runbooks"][0]
    citation = {
        "type": "cortex_search_citation", "doc_id": doc_id,
        "doc_title": title, "text": excerpt,
    }
    advice = "First check whether the source file arrived in S3."
    answers = {
        COUNT_QUESTION.casefold(): (f"Failed runs: {failed_runs}", []),
        RUNBOOK_QUESTION.casefold(): (advice, [citation]),
        COMBINED_QUESTION.casefold(): (f"Failed runs: {failed_runs}\n\n{advice}", [citation]),
        OWNER_QUESTION.casefold(): (f"Failed runs: {failed_runs}\n\nOwner: {owner}", []),
        AMBIGUOUS_QUESTION.casefold(): (
            "Which pipeline do you mean, and do you want failed attempts or completed runs?", []
        ),
    }
    if question not in answers:
        raise ValueError("Choose one of the five preset questions for the offline preview.")
    answer, sources = answers[question]
    return {"content": [{"type": "text", "text": answer, "annotations": sources}]}
