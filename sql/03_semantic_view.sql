USE SCHEMA PIPELINE_AGENT_DEMO.DEMO;

CREATE OR REPLACE SEMANTIC VIEW PIPELINE_METRICS
    TABLES (
        runs AS FINAL_PIPELINE_RUNS PRIMARY KEY (RUN_ID),
        pipelines AS PIPELINES PRIMARY KEY (PIPELINE_ID)
    )
    RELATIONSHIPS (
        runs_to_pipeline AS runs(PIPELINE_ID) REFERENCES pipelines(PIPELINE_ID)
    )
    DIMENSIONS (
        pipelines.pipeline_name AS PIPELINE_NAME
            COMMENT = 'Display name including Orders, Inventory and Payments.',
        pipelines.owner_team AS OWNER_TEAM COMMENT = 'Team responsible for the pipeline.',
        runs.finished_date AS FINISHED_DATE COMMENT = 'Calendar date of the final attempt.',
        runs.final_status AS FINAL_STATUS COMMENT = 'Terminal status of the completed run.'
    )
    METRICS (
        runs.completed_run_count AS COUNT(RUN_ID),
        runs.failed_runs AS SUM(IFF(FINAL_STATUS = 'FAILED', 1, 0))
            COMMENT = 'Count each run once when its final attempt is failed. Exclude unfinished runs and retries recovered by success.',
        runs.avg_final_attempt_seconds AS AVG(FINAL_ATTEMPT_SECONDS)
            COMMENT = 'Average duration of the final attempt in seconds.'
    )
    COMMENT = 'Completed pipeline runs at one row per run, with the owning pipeline.'
    COPY GRANTS;
