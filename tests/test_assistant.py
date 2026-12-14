import json
import unittest

from assistant_demo.demo import COMBINED_QUESTION, ROOT, demo_metrics, offline_answer
from assistant_demo.evaluate import evaluate, runbook_supported
from assistant_demo.seed import seed_sql
from assistant_demo.snowflake_client import answer_and_sources, finish_run, read_rpc, returned_sql, tool_payload


class AssistantTests(unittest.TestCase):
    def test_retry_and_pending_retry_are_excluded(self):
        self.assertEqual(demo_metrics(), (1, "Commerce Data"))

    def test_fixture_and_seed_sql_match(self):
        self.assertEqual((ROOT / "sql/02_seed.sql").read_text(), seed_sql())

    def test_offline_evaluation_covers_five_cases(self):
        results = evaluate(offline_answer, *demo_metrics())
        self.assertEqual(len(results), 5)
        self.assertTrue(all(item["passed"] for item in results), results)

    def test_correct_answer_with_wrong_runbook_fails(self):
        answer, sources = answer_and_sources(offline_answer(COMBINED_QUESTION))
        wrong = [dict(sources[0], doc_title="Inventory Pipeline Runbook")]
        self.assertFalse(runbook_supported(answer, wrong))
        self.assertFalse(runbook_supported(answer, []))

    def test_incorrect_count_fails_even_with_correct_citation(self):
        def bad_answer(question):
            response = offline_answer(question)
            response["content"][0]["text"] = response["content"][0]["text"].replace(
                "Failed runs: 1", "Failed runs: 2"
            )
            return response

        results = {item["case"]: item for item in evaluate(bad_answer, *demo_metrics())}
        self.assertFalse(results["combined"]["passed"])
        self.assertTrue(results["retrieval"]["passed"])

    def test_mcp_supports_structured_and_text_wrappers(self):
        response = offline_answer(COMBINED_QUESTION)
        wrapped = {"id": 1, "result": {"structuredContent": response}}
        self.assertEqual(tool_payload(wrapped), response)
        text_wrapped = {"result": {"content": [{"text": json.dumps(response)}]}}
        self.assertEqual(tool_payload(text_wrapped), response)

    def test_sse_waits_for_matching_response(self):
        events = ["data: {\"id\": 9}", "", "data: {\"id\": 1,", "data: \"result\": {}}", ""]
        self.assertEqual(read_rpc(events), {"id": 1, "result": {}})

    def test_mcp_errors_are_reported(self):
        with self.assertRaises(ValueError):
            tool_payload({"error": {"code": -32603}})
        with self.assertRaises(ValueError):
            read_rpc(["data: {\"id\": 9}"])
        with self.assertRaises(ValueError):
            finish_run({"status": "failed"}, None)

    def test_generated_sql_is_visible_when_returned(self):
        result = {"content": [{"type": "tool_result", "tool_result": {
            "type": "cortex_analyst_text_to_sql",
            "content": [{"type": "json", "json": {"sql": "SELECT 1"}}],
        }}]}
        self.assertEqual(returned_sql(result), ["SELECT 1"])


if __name__ == "__main__":
    unittest.main()
