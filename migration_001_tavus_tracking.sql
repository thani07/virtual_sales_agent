-- MIGRATION: Add Tavus objective/guardrail tracking
-- Run this against your existing ai_sales_agent database

-- 1. New columns on conversations
ALTER TABLE conversations
    ADD COLUMN IF NOT EXISTS objectives_id    VARCHAR,
    ADD COLUMN IF NOT EXISTS replica_id       VARCHAR,
    ADD COLUMN IF NOT EXISTS memory_store_key VARCHAR;

-- 2. Objective completions table
CREATE TABLE IF NOT EXISTS objective_completions (
    id                UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id   UUID        NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    objective_name    VARCHAR(100) NOT NULL,
    output_variables  JSONB       DEFAULT '{}',
    completed_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. Guardrail triggers table
CREATE TABLE IF NOT EXISTS guardrail_triggers (
    id                UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id   UUID        NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    guardrail_name    VARCHAR(100) NOT NULL,
    guardrail_id      VARCHAR(50),
    trigger_context   TEXT,
    triggered_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 4. New indexes
CREATE INDEX IF NOT EXISTS idx_obj_comp_conv       ON objective_completions(conversation_id);
CREATE INDEX IF NOT EXISTS idx_obj_comp_name       ON objective_completions(objective_name);
CREATE INDEX IF NOT EXISTS idx_guardrail_trig_conv ON guardrail_triggers(conversation_id);
CREATE INDEX IF NOT EXISTS idx_conv_tavus_id       ON conversations(tavus_conversation_id);
CREATE INDEX IF NOT EXISTS idx_orders_stripe       ON orders(stripe_session_id);
CREATE INDEX IF NOT EXISTS idx_sub_renewal         ON subscriptions(renewal_date);

-- 5. Fix enum typos (if not already fixed)
-- NOTE: PostgreSQL doesn't support ALTER TYPE RENAME VALUE directly.
-- If you have existing data with the typo values, run these:
-- For conversation_status 'in_progess' -> you'd need to recreate the enum
-- For order_type 'downfrade' -> same issue
-- Since this is early stage, easiest fix: drop and recreate the enums
-- Only run these if the DB is fresh or you can afford to recreate:

-- ALTER TYPE order_type RENAME VALUE 'downfrade' TO 'downgrade';  -- PG 10+
-- ALTER TYPE conversation_status RENAME VALUE 'in_progess' TO 'in_progress';  -- PG 10+
