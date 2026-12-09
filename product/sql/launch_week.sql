-- Launch-week usage (Dec 2 to 6, 2026), for the traction report. Read-only, Postgres.
-- Window: 2026-12-02 00:00 to 2026-12-07 00:00 America/New_York. Days and weeks are
-- counted in New York time. Same definitions as product/sql/usage.sql.
-- To count outside users only, put the team's emails in the `team` list below.
WITH
params AS (
    SELECT timestamptz '2026-12-02 00:00 America/New_York' AS lo,
           timestamptz '2026-12-07 00:00 America/New_York' AS hi
),
team AS (
    SELECT unnest(ARRAY[]::text[]) AS email  -- e.g. ARRAY['a@nyu.edu', 'b@nyu.edu']
),
counted_users AS (
    SELECT id FROM users WHERE lower(email) NOT IN (SELECT lower(email) FROM team)
),
runs AS (
    SELECT r.* FROM agent_runs r CROSS JOIN params
    WHERE r.started_at >= params.lo AND r.started_at < params.hi
      AND r.user_id IN (SELECT id FROM counted_users)
),
proposal_result AS (
    SELECT p.id, p.user_id, p.conversation_id, a.approved_at,
           a.id IS NOT NULL AS approved,
           json_array_length(p.actions) = count(DISTINCT o.action_index)
               FILTER (WHERE o.status = 'succeeded') AS all_succeeded
    FROM proposals p
    JOIN conversations c ON c.id = p.conversation_id
    CROSS JOIN params
    LEFT JOIN approvals a ON a.proposal_id = p.id
    LEFT JOIN outcomes o ON o.proposal_id = p.id
    WHERE c.created_at >= params.lo AND c.created_at < params.hi
      AND p.user_id IN (SELECT id FROM counted_users)
    GROUP BY p.id, a.id
),
conversation_result AS (
    SELECT c.id,
           CASE
               WHEN bool_or(r.approved AND r.all_succeeded) THEN 'completed'
               WHEN bool_or(r.approved) THEN 'failed after approval'
               WHEN c.updated_at < now() - interval '30 minutes' THEN 'abandoned'
               ELSE 'in progress'
           END AS outcome
    FROM conversations c
    JOIN proposal_result r ON r.conversation_id = c.id
    GROUP BY c.id
),
active AS (
    SELECT user_id,
           count(DISTINCT (started_at AT TIME ZONE 'America/New_York')::date) AS days
    FROM runs GROUP BY user_id
),
completed AS (
    SELECT user_id, conversation_id, min(approved_at) AS approved_at
    FROM proposal_result WHERE approved AND all_succeeded
    GROUP BY user_id, conversation_id
),
two_in_a_week AS (
    SELECT user_id
    FROM completed
    GROUP BY user_id, date_trunc('week', approved_at AT TIME ZONE 'America/New_York')
    HAVING count(*) >= 2
),
time_to_approval AS (
    SELECT min(r.approved_at) - min(m.created_at) AS took
    FROM proposal_result r
    JOIN messages m ON m.conversation_id = r.conversation_id AND m.role = 'user'
    WHERE r.approved
    GROUP BY r.conversation_id
)
SELECT 1 AS n, 'active users (ran the agent at least once)' AS measure, count(*)::text AS value FROM active
UNION ALL SELECT 2, 'returning users (2+ New York days)', count(*)::text FROM active WHERE days >= 2
UNION ALL SELECT 3, 'requests (agent runs)', count(*)::text FROM runs
UNION ALL SELECT 4, 'requests ending in an approved change',
    count(*) FILTER (WHERE a.id IS NOT NULL)::text
    FROM runs r LEFT JOIN proposals p ON p.run_id = r.id LEFT JOIN approvals a ON a.proposal_id = p.id
UNION ALL SELECT 5, 'scenario 1 conversations (sample size)', count(*)::text FROM conversation_result
UNION ALL SELECT 6, 'scenario 1: completed', count(*)::text FROM conversation_result WHERE outcome = 'completed'
UNION ALL SELECT 7, 'scenario 1: failed after approval', count(*)::text FROM conversation_result WHERE outcome = 'failed after approval'
UNION ALL SELECT 8, 'scenario 1: abandoned', count(*)::text FROM conversation_result WHERE outcome = 'abandoned'
UNION ALL SELECT 9, 'scenario 1: in progress', count(*)::text FROM conversation_result WHERE outcome = 'in progress'
UNION ALL SELECT 10, 'users with two completed reviews in one week', count(DISTINCT user_id)::text FROM two_in_a_week
UNION ALL SELECT 11, 'approved conversations (sample for the median)', count(*)::text FROM time_to_approval
UNION ALL SELECT 12, 'median first message to approval',
    coalesce((percentile_cont(0.5) WITHIN GROUP (ORDER BY took))::text, 'none') FROM time_to_approval
UNION ALL SELECT 13, 'counted at', to_char(now() AT TIME ZONE 'America/New_York', 'YYYY-MM-DD HH24:MI') || ' New York'
ORDER BY n;
