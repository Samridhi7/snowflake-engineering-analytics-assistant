# Snowflake Engineering Analytics Assistant

An engineering analytics demo that answers questions about pipeline outcomes and finds supporting troubleshooting instructions. The examples use synthetic Orders, Inventory, and Payments data and synthetic runbooks.

**Try it.** Ask how many Orders pipeline runs ultimately failed and what the runbook says to check first. The expected result is **one failed run** and an instruction to **check whether the source file arrived in S3**, with the Orders runbook excerpt as evidence.

## How it works

| Layer | Responsibility |
| --- | --- |
| Snowflake data model | `PIPELINE_ATTEMPTS` stores one row per attempt. `FINAL_PIPELINE_RUNS` selects the latest attempt per run and keeps finalized runs. `PIPELINES` stores the name and owner. |
| Semantic view | `PIPELINE_METRICS` relates completed runs to the pipeline directory. It defines completed-run count, failed-run count, final-attempt duration, and dimensions for pipeline, owner, date, and status. |
| Cortex Agent | Cortex Analyst translates metric questions into SQL. Cortex Search retrieves runbook passages. The agent combines the two tools for mixed questions. |
| Streamlit | The app calls the agent through a Snowflake-managed MCP server and displays the returned citations. An optional button calls `AI_COMPLETE` to turn the first excerpt into a checklist. |
| Evaluation | Reference SQL checks numeric answers independently. The five cases cover counts, runbook retrieval, combined answers, a multi-table question, and ambiguity. |

Run 101 failed on its first attempt and recovered on retry. Run 102 ended in failure. Run 104 was still awaiting retry. The failed-run metric counts run 102 once. Use a terminal signal emitted by your scheduler when adapting the model to actual telemetry.

## Run the credential-free preview

Use Python 3.11 or newer. The unit tests and CLI evaluation use the standard library.

```sh
python3 -m unittest discover -s tests -v
python3 -m assistant_demo.evaluate
```

For the UI, install its dependencies and launch Streamlit.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Select **Offline preview** to try preset questions. The local preview is deterministic and uses SQLite plus the included fixture. Its evaluation verifies fixture logic, citation handling, and response checks. Use Snowflake Cortex mode to evaluate model behavior and latency.

## Set up live Snowflake Cortex

Use a development account and region with Cortex Agents, Cortex Search, semantic views, and managed MCP. An account administrator provisions the database, warehouse, and demo roles. For the local sandbox app, use a short-lived Snowflake programmatic access token scoped to the app role and follow the account's network policy. For a shared app, use OAuth and a reviewed identity model.

1. In Snowsight, run `sql/00_admin.sql` as an administrator. Grant `PIPELINE_AGENT_OWNER` to the setup identity and `PIPELINE_AGENT_APP` to the demo app identity. Set the app identity's default role accordingly and ensure it can use the configured agent.
2. As `PIPELINE_AGENT_OWNER`, run `01_schema.sql` through `05_agent_and_mcp.sql` in order. The fixture SQL is already generated. To change it, edit `data/demo.json` and run `python -m assistant_demo.seed`.
3. Run `sql/06_validate.sql` as the setup role or app role. Check the independent Orders count, the semantic-view results, and the data-quality queries. Confirm Search by asking a runbook-only question in Snowsight before trying the app.
4. Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` locally, fill in the account identifier, user, and token, and launch the app. Select **Snowflake Cortex**. The optional checklist needs a permitted model, an AI Functions database role, and the account-level or per-function privilege for `AI_COMPLETE`.
5. For a repeatable live check, configure a Snowflake connector profile named `pipeline_app` with the demo role. Run the evaluation below.

```sh
python -m assistant_demo.evaluate --connection pipeline_app --output results/live.json
```

The evaluator returns a failing exit code if a check fails. Review the saved answer, citation titles, response latency, and any generated SQL returned by Cortex. If the SQL is absent from the response, open the run in Snowsight and inspect the Analyst or SQL tool. Compare its filters, aggregation grain, and joins with the independent query in `sql/06_validate.sql`. A single evaluation run is a regression check. Collect repeated measurements on the target account before reporting a live latency distribution.

## Repository layout and companion project

- [Data and expected behavior](data/demo.json)
- [Snowflake setup and metric checks](sql/)
- [Application and client](app.py) and [evaluation package](assistant_demo/)
- [Local tests](tests/)
- The **Governed AI Platform Toolkit** is the companion repository. Point it at this agent to schedule checks and monitor usage.

## Snowflake references

[Semantic views](https://docs.snowflake.com/en/user-guide/views-semantic/sql) · [Cortex Agents](https://docs.snowflake.com/en/sql-reference/sql/create-agent) · [Managed MCP](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents-mcp) · [AI_COMPLETE privileges](https://docs.snowflake.com/en/user-guide/snowflake-cortex/aisql-privileges-and-access)
