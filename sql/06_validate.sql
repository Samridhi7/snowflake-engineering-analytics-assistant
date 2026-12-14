USE SCHEMA PIPELINE_AGENT_DEMO.DEMO;
USE WAREHOUSE PIPELINE_AGENT_WH;

-- Independent reference count, expecting 1 for the included synthetic fixture.
WITH latest AS (
    SELECT p.PIPELINE_NAME, a.STATUS, a.IS_FINAL,
        ROW_NUMBER() OVER (PARTITION BY a.RUN_ID ORDER BY a.ATTEMPT_NO DESC) AS position
    FROM PIPELINE_ATTEMPTS a JOIN PIPELINES p ON a.PIPELINE_ID = p.PIPELINE_ID
)
SELECT COUNT(*) AS REFERENCE_FAILED_RUNS
FROM latest
WHERE position = 1 AND IS_FINAL AND PIPELINE_NAME = 'Orders' AND STATUS = 'FAILED';

-- Direct semantic view result. Orders should have 1 failed run and 3 completed runs.
SELECT * FROM SEMANTIC_VIEW(
    PIPELINE_METRICS
    DIMENSIONS pipelines.pipeline_name, pipelines.owner_team
    METRICS runs.failed_runs, runs.completed_run_count
);

-- Each of these data-quality queries should return zero rows.
SELECT RUN_ID, ATTEMPT_NO FROM PIPELINE_ATTEMPTS
GROUP BY RUN_ID, ATTEMPT_NO HAVING COUNT(*) > 1;

SELECT a.RUN_ID
FROM PIPELINE_ATTEMPTS a LEFT JOIN PIPELINES p ON a.PIPELINE_ID = p.PIPELINE_ID
WHERE p.PIPELINE_ID IS NULL;

SELECT RUN_ID FROM FINAL_PIPELINE_RUNS GROUP BY RUN_ID HAVING COUNT(*) > 1;
