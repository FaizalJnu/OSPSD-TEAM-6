-- Scenario 2 for the Dec 8 staging extract. See TRACTION.md for the cohort.
-- In a private, read-only transaction, supply the same exclusions as launch_week.sql
-- and the run labels as transaction-local JSON. Example with invented values only:
--   BEGIN READ ONLY;
--   SET LOCAL meeting_prep.excluded_emails = '["internal@example.invalid"]';
--   SET LOCAL meeting_prep.review_questions = '{"example1":true,"example2":false}';
--   (run the SELECT below)
--   ROLLBACK;
-- Label the question, independent of the answer. True means asking about an
-- existing upcoming review. Creating or changing a meeting is false. Leave
-- unknown intentions unlabelled. Share only the aggregate result.
WITH params AS (
    SELECT nullif(current_setting('meeting_prep.excluded_emails', true), '')::jsonb AS excluded,
           nullif(current_setting('meeting_prep.review_questions', true), '')::jsonb AS labels
),
cohort AS (
    SELECT r.*, p.labels -> r.id AS question
    FROM agent_runs r
    JOIN users u ON u.id = r.user_id
    CROSS JOIN params p
    WHERE r.started_at >= timestamptz '2026-12-02 00:00 America/New_York'
      AND r.started_at <  timestamptz '2026-12-07 00:00 America/New_York'
      AND lower(u.email) NOT IN (
          SELECT lower(email) FROM jsonb_array_elements_text(p.excluded) AS e(email)
      )
),
-- The launch build saved a turn's messages together, without a run_id.
-- Require a single user prompt and reject ambiguous matches across turns.
turns AS (
    SELECT r.*, m.prompts, m.overlap, m.reply
    FROM cohort r
    CROSS JOIN LATERAL (
        SELECT count(*) FILTER (WHERE role = 'user') AS prompts,
               bool_or(EXISTS (
                   SELECT FROM agent_runs other
                   WHERE other.user_id = r.user_id AND other.conversation_id = r.conversation_id
                     AND other.id <> r.id AND m.created_at BETWEEN other.started_at AND other.ended_at
               )) AS overlap,
               (array_agg(
                   role = 'assistant' AND content ~ '[^[:space:]]'
                   AND coalesce(tool_calls::jsonb, 'null'::jsonb) IN ('null'::jsonb, '[]'::jsonb)
                   ORDER BY position DESC
               ))[1] AS reply
        FROM messages m
        WHERE m.user_id = r.user_id AND m.conversation_id = r.conversation_id
          AND m.created_at BETWEEN r.started_at AND r.ended_at
    ) m
),
totals AS (
    SELECT count(*) AS runs,
           count(DISTINCT user_id) AS accounts,
           count(*) FILTER (WHERE jsonb_typeof(question) = 'boolean') AS labelled,
           bool_or(question = 'true'::jsonb AND (prompts <> 1 OR overlap)) AS ambiguous,
           count(*) FILTER (WHERE question = 'true'::jsonb) AS questions,
           count(*) FILTER (
               WHERE question = 'true'::jsonb AND stop_reason = 'completed'
                 AND error IS NULL AND reply
                 AND NOT EXISTS (
                     SELECT FROM jsonb_array_elements(steps::jsonb) step
                     WHERE step -> 'error' IS DISTINCT FROM 'null'::jsonb
                 )
                 AND NOT EXISTS (
                     SELECT FROM proposals p WHERE p.user_id = t.user_id AND p.run_id = t.id
                 )
           ) AS answered
    FROM turns t
),
checked AS (
    SELECT t.*, CASE
        WHEN coalesce(jsonb_array_length(excluded), 0) = 0 THEN 'missing exclusions'
        WHEN runs <> 5 OR accounts <> 2 THEN 'check cohort'
        WHEN labelled <> runs OR (SELECT count(*) FROM jsonb_object_keys(labels)) <> runs
            THEN 'check labels'
        WHEN ambiguous THEN 'check message mapping'
        ELSE 'ready'
    END AS status
    FROM totals t CROSS JOIN params
)
SELECT status,
       CASE WHEN status = 'ready' THEN questions END AS questions,
       CASE WHEN status = 'ready' THEN answered END AS answered,
       CASE WHEN status = 'ready' THEN round(100.0 * answered / nullif(questions, 0), 1) END AS percent,
       now() AT TIME ZONE 'America/New_York' AS extracted_ny
FROM checked;
