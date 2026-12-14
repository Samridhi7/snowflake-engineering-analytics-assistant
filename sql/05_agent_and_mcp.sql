USE SCHEMA PIPELINE_AGENT_DEMO.DEMO;

CREATE OR REPLACE AGENT PIPELINE_ASSISTANT COPY GRANTS
    COMMENT = 'Answers questions using synthetic pipeline telemetry and runbooks'
    FROM SPECIFICATION
$$
models:
  orchestration: auto
instructions:
  orchestration: >-
    Use PipelineAnalyst for counts and team ownership. Use RunbookSearch for
    troubleshooting instructions. A question requiring both should call both.
    If the user asks how many failures there were without specifying the
    pipeline and whether they mean attempts or completed runs, ask for clarification.
    The structured tool only answers completed-run metrics. For unsupported
    attempt-level counts, explain the limitation. Never infer the cause of a
    historical failure from a generic runbook.
  response: >-
    Be concise. Preserve source citations for statements based on runbooks.
    If the caller specifies a response format, follow it while retaining citations.
    State when evidence is missing.
  sample_questions:
    - question: "How many Orders pipeline runs ultimately failed, and what does the runbook say to check first?"
    - question: "Which team owns the Orders pipeline, and how many Orders runs ultimately failed?"
tools:
  - tool_spec:
      type: cortex_analyst_text_to_sql
      name: PipelineAnalyst
      description: "Counts completed runs and groups them by pipeline name, date or owning team."
  - tool_spec:
      type: cortex_search
      name: RunbookSearch
      description: "Finds cited troubleshooting steps in the synthetic pipeline runbooks."
tool_resources:
  PipelineAnalyst:
    semantic_view: PIPELINE_AGENT_DEMO.DEMO.PIPELINE_METRICS
    execution_environment:
      type: warehouse
      warehouse: PIPELINE_AGENT_WH
      query_timeout: 45
  RunbookSearch:
    search_service: PIPELINE_AGENT_DEMO.DEMO.RUNBOOK_SEARCH
    max_results: "3"
    title_column: DOC_TITLE
    id_column: DOC_ID
$$;

CREATE OR REPLACE MCP SERVER PIPELINE_MCP FROM SPECIFICATION
$$
tools:
  - title: Pipeline Analytics Assistant
    name: ask_pipeline_agent
    identifier: PIPELINE_AGENT_DEMO.DEMO.PIPELINE_ASSISTANT
    type: CORTEX_AGENT_RUN
    description: "Answer questions about synthetic pipeline outcomes and runbooks."
$$;

GRANT USAGE ON AGENT PIPELINE_ASSISTANT TO ROLE PIPELINE_AGENT_APP;
GRANT USAGE ON MCP SERVER PIPELINE_MCP TO ROLE PIPELINE_AGENT_APP;
GRANT USAGE ON CORTEX SEARCH SERVICE RUNBOOK_SEARCH TO ROLE PIPELINE_AGENT_APP;
GRANT SELECT ON SEMANTIC VIEW PIPELINE_METRICS TO ROLE PIPELINE_AGENT_APP;
GRANT SELECT ON VIEW FINAL_PIPELINE_RUNS TO ROLE PIPELINE_AGENT_APP;
GRANT SELECT ON TABLE PIPELINES TO ROLE PIPELINE_AGENT_APP;
-- For independent reference queries in this synthetic demo only.
GRANT SELECT ON TABLE PIPELINE_ATTEMPTS TO ROLE PIPELINE_AGENT_APP;
