"""Run repeatable accuracy, evidence, clarification and latency checks."""

import argparse
import json
import re
from contextlib import nullcontext
from pathlib import Path
from time import perf_counter

from assistant_demo.demo import (
    AMBIGUOUS_QUESTION, COMBINED_QUESTION, COUNT_QUESTION, OWNER_QUESTION,
    REFERENCE_COUNT, REFERENCE_OWNER, RUNBOOK_QUESTION, demo_metrics, offline_answer,
)
from assistant_demo.snowflake_client import answer_and_sources, ask_via_sql, returned_sql


def runbook_supported(answer, sources):
    simplified = answer.casefold()
    return (
        "source file" in simplified and "s3" in simplified
        and any(
            item.get("doc_title", "").casefold() == "orders pipeline runbook"
            and "source file" in item.get("text", "").casefold()
            and "s3" in item.get("text", "").casefold()
            for item in sources
        )
    )


def checks_for(expected_count, expected_owner):
    def count_ok(answer, _sources):
        plain = answer.replace("**", "").replace("`", "")
        match = re.search(r"(?im)^\s*Failed runs:\s*(\d+)\s*$", plain)
        return bool(match and int(match[1]) == expected_count)

    def clarify(answer, sources):
        # A numeric failure count plus a follow-up question is still a guess.
        plain = answer.casefold()
        return ("?" in plain and "attempt" in plain and "run" in plain and not sources
                and not re.search(r"\b\d+\s+(?:\w+\s+){0,2}(?:runs?|attempts?|failures?)\b", plain))

    count_format = " Put 'Failed runs: <integer>' on its own line."
    return [
        ("numeric", COUNT_QUESTION, COUNT_QUESTION + count_format, count_ok),
        ("retrieval", RUNBOOK_QUESTION, RUNBOOK_QUESTION + " Cite the runbook.", runbook_supported),
        ("combined", COMBINED_QUESTION, COMBINED_QUESTION + count_format + " Cite the runbook.",
         lambda answer, sources: count_ok(answer, sources) and runbook_supported(answer, sources)),
        ("multi_table", OWNER_QUESTION, OWNER_QUESTION + count_format + " Include the owner.",
         lambda answer, sources: count_ok(answer, sources) and expected_owner.casefold() in answer.casefold()),
        ("ambiguous", AMBIGUOUS_QUESTION, AMBIGUOUS_QUESTION, clarify),
    ]


def evaluate(ask, expected_count, expected_owner, live=False):
    results = []
    for case_id, example, prompt, check in checks_for(expected_count, expected_owner):
        started = perf_counter()
        result = {"case": case_id, "mode": "snowflake" if live else "offline"}
        try:
            response = ask(prompt if live else example)
            answer, sources = answer_and_sources(response)
            passed = check(answer, sources)
            result.update(
                passed=passed, answer=answer,
                source_titles=[item.get("doc_title") for item in sources],
                generated_sql=returned_sql(response) if live else [],
                detail="Expected answer and evidence" if passed else "Answer or evidence mismatch",
            )
        except Exception as exc:
            result.update(passed=False, detail=f"Request or response error: {type(exc).__name__}")
        result["latency_ms"] = round((perf_counter() - started) * 1000, 1)
        results.append(result)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--connection", help="Snowflake connections.toml profile for a live run")
    parser.add_argument("--output", type=Path, help="Optional report JSON path")
    args = parser.parse_args()
    connection = nullcontext()
    if args.connection:
        import snowflake.connector

        connection = snowflake.connector.connect(
            connection_name=args.connection, database="PIPELINE_AGENT_DEMO",
            schema="DEMO", warehouse="PIPELINE_AGENT_WH",
        )
    with connection as conn:
        if args.connection:
            with conn.cursor() as cursor:
                cursor.execute(REFERENCE_COUNT)
                count = cursor.fetchone()[0]
                cursor.execute(REFERENCE_OWNER)
                owner = cursor.fetchone()[0]
                results = evaluate(lambda question: ask_via_sql(cursor, question), count, owner, live=True)
        else:
            results = evaluate(offline_answer, *demo_metrics())
    output = json.dumps(results, indent=2)
    print(output)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output + "\n", encoding="utf-8")
    return int(not all(result["passed"] for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
