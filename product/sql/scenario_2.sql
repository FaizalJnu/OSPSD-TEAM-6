-- Scenario 2 ("what's on for my next review?") in launch week, for the traction report.
-- Read-only, Postgres. Same window and cohort as product/sql/launch_week.sql. It returns
-- counts only, never a message or an address.
--
-- A question counts as scenario 2 when it asks about a review, a meeting or the calendar
-- ("what's on", "what do I have", "when is", "which review") and does not ask to prepare,
-- create, schedule, book or move one. Other wordings are missed.
-- Answered: the run completed with a reply and no tool returned an error (BRIEF.md).
--
-- To fill the outside_users column, put the team and TA emails in the `team` list below.
-- With an empty list, both columns count everyone.
WITH
params AS (
    SELECT timestamptz '2026-12-02 00:00 America/New_York' AS lo,
           timestamptz '2026-12-07 00:00 America/New_York' AS hi
),
team AS (
    SELECT unnest(ARRAY[]::text[]) AS email  -- e.g. ARRAY['a@nyu.edu', 'b@nyu.edu']
),
runs AS (
    SELECT r.*, lower(u.email) IN (SELECT lower(email) FROM team) AS internal
    FROM agent_runs r
    CROSS JOIN params
    JOIN users u ON u.id = r.user_id
    WHERE r.started_at >= params.lo AND r.started_at < params.hi
),
-- A run saves its question and its replies together, when it ends.
questions AS (
    SELECT r.* FROM runs r
    WHERE EXISTS (
        SELECT 1 FROM messages m
        WHERE m.conversation_id = r.conversation_id
          AND m.created_at BETWEEN r.started_at AND r.ended_at
          AND m.role = 'user'
          AND m.content ~* '(what.?s|what is|what do i have|when.?s|when is|which|anything) .*(review|meeting|calendar)'
          AND m.content !~* '\m(prepare|prep|create|schedule|book|propose|move|make|set up)\M'
    )
),
results AS (
    SELECT q.id, q.internal,
           q.stop_reason = 'completed' AND EXISTS (
               SELECT 1 FROM messages m
               WHERE m.conversation_id = q.conversation_id
                 AND m.created_at BETWEEN q.started_at AND q.ended_at
                 AND m.role = 'assistant' AND coalesce(m.content, '') <> ''
           ) AS replied,
           EXISTS (
               SELECT 1 FROM json_array_elements(q.steps) AS step
               WHERE step ->> 'error' IS NOT NULL
           ) AS tool_error
    FROM questions q
)
SELECT 1 AS n, 'all requests in the window' AS measure,
       count(*) FILTER (WHERE NOT internal) AS outside_users, count(*) AS all_accounts FROM runs
UNION ALL SELECT 2, 'scenario 2 questions',
       count(*) FILTER (WHERE NOT internal), count(*) FROM results
UNION ALL SELECT 3, 'answered: a complete reply and no tool error',
       count(*) FILTER (WHERE NOT internal AND replied AND NOT tool_error),
       count(*) FILTER (WHERE replied AND NOT tool_error) FROM results
UNION ALL SELECT 4, 'not answered: a tool error',
       count(*) FILTER (WHERE NOT internal AND tool_error),
       count(*) FILTER (WHERE tool_error) FROM results
UNION ALL SELECT 5, 'not answered: no complete reply',
       count(*) FILTER (WHERE NOT internal AND NOT replied AND NOT tool_error),
       count(*) FILTER (WHERE NOT replied AND NOT tool_error) FROM results
ORDER BY n;
