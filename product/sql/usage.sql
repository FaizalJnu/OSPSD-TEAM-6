-- Usage queries for the traction report and the usage page (B9).
-- Read-only, Postgres. Run all of them:
--   psql "$DATABASE_URL" -f product/sql/usage.sql
-- Every query counts everyone, teammates and test accounts included.
-- The launch announcement pointed at staging, so use staging for launch-week
-- reporting and report production separately. Queries have no date filter.
--
-- Definitions:
--   scenario 1 conversation  a conversation where the agent proposed changes
--   completed                a proposal in it was approved and every change succeeded
--   failed after approval    approved, but a change failed or its result is unknown
--   abandoned                nothing approved and no activity for 30 minutes
--   in progress              nothing approved, active in the last 30 minutes
--   request                  one agent run (one user message the agent answered)


-- 1. Scenario 1 conversations by outcome
WITH proposal_result AS (
    SELECT
        p.id,
        p.conversation_id,
        a.id IS NOT NULL AS approved,
        json_array_length(p.actions) = count(DISTINCT o.action_index)
            FILTER (WHERE o.status = 'succeeded') AS all_succeeded
    FROM proposals p
    LEFT JOIN approvals a ON a.proposal_id = p.id
    LEFT JOIN outcomes o ON o.proposal_id = p.id
    GROUP BY p.id, a.id
),
conversation_result AS (
    SELECT
        c.id,
        CASE
            WHEN bool_or(r.approved AND r.all_succeeded) THEN 'completed'
            WHEN bool_or(r.approved) THEN 'failed after approval'
            WHEN c.updated_at < now() - interval '30 minutes' THEN 'abandoned'
            ELSE 'in progress'
        END AS outcome
    FROM conversations c
    JOIN proposal_result r ON r.conversation_id = c.id
    GROUP BY c.id
)
SELECT
    outcome,
    count(*) AS conversations,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS percent
FROM conversation_result
GROUP BY outcome
ORDER BY conversations DESC;


-- 2. Requests that ended in an approved change
SELECT
    count(*) AS requests,
    count(*) FILTER (WHERE a.id IS NOT NULL) AS ended_in_approved_change,
    round(100.0 * count(*) FILTER (WHERE a.id IS NOT NULL) / nullif(count(*), 0), 1) AS percent
FROM agent_runs r
LEFT JOIN proposals p ON p.run_id = r.id
LEFT JOIN approvals a ON a.proposal_id = p.id;


-- 3. Returning users: used the product on two or more different days
WITH active_days AS (
    SELECT user_id, count(DISTINCT started_at::date) AS days
    FROM agent_runs
    GROUP BY user_id
)
SELECT
    count(*) AS active_users,
    count(*) FILTER (WHERE days >= 2) AS returning_users
FROM active_days;


-- 4. Brief metric: users who completed scenario 1 twice in the same week (target: 3)
WITH completed AS (
    SELECT p.user_id, p.conversation_id, min(a.approved_at) AS approved_at
    FROM proposals p
    JOIN approvals a ON a.proposal_id = p.id
    JOIN outcomes o ON o.proposal_id = p.id AND o.status = 'succeeded'
    GROUP BY p.id, p.user_id, p.conversation_id
    HAVING count(DISTINCT o.action_index) = json_array_length(p.actions)
),
per_week AS (
    SELECT user_id, date_trunc('week', approved_at) AS week
    FROM completed
    GROUP BY user_id, week
    HAVING count(DISTINCT conversation_id) >= 2
)
SELECT count(DISTINCT user_id) AS users_with_two_reviews_in_a_week
FROM per_week;


-- 5. Brief metric: median time from first message to approval (target: 3 minutes)
WITH first_approval AS (
    SELECT p.conversation_id, min(a.approved_at) AS approved_at
    FROM proposals p
    JOIN approvals a ON a.proposal_id = p.id
    GROUP BY p.conversation_id
),
first_message AS (
    SELECT conversation_id, min(created_at) AS sent_at
    FROM messages
    WHERE role = 'user'
    GROUP BY conversation_id
)
SELECT
    count(*) AS approved_conversations,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY f.approved_at - m.sent_at) AS median_time_to_approval
FROM first_approval f
JOIN first_message m USING (conversation_id);
