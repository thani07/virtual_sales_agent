-- ENUMS --

CREATE TYPE vendor_name AS ENUM (
    'adobe',
    'microsoft'
);

CREATE TYPE adobe_plan_type AS ENUM (
    'individual',
    'teams',
    'enterprise_etla',
    'unsure'
);
 
CREATE TYPE adobe_sku_type AS ENUM (
    'all_apps',
    'single_app',
    'acrobat'
);
 
CREATE TYPE primary_use_case AS ENUM (
    'graphic',
    'video_editing',
    'marketing',
    'pdf_editing_only',
    'esign_workflows',
    'light_use'
);
 
CREATE TYPE m365_plan_type AS ENUM (
    'microsoft_365_business_basic',
    'microsoft_365_business_standard',
    'microsoft_365_business_premium'
);

CREATE TYPE subscription_term AS ENUM (
    'monthly',
    'annual_paid_monthly',
    'annual_prepaid',
    'multi_year'
);
 
CREATE TYPE subscription_status AS ENUM (
    'active',
    'inactive',
    'cancelled',
    'past_due',
    'trialing'
);
 
CREATE TYPE billing_cycle AS ENUM (
    'monthly',
    'annual'
);
 
CREATE TYPE conversation_status AS ENUM (
    'in_progress',
    'completed',
    'recommended',
    'archived'
);
 
CREATE TYPE migration_path AS ENUM (
    'none',
    'individual_to_teams_vip',
    'individual_to_enterprise',
    'teams_to_enterprise',
    'consolidate_renewals',
    'm365_basic_to_standard',
    'm365_standard_to_premium',
    'other'
);
 
CREATE TYPE order_type AS ENUM (
    'new',
    'upgrade',
    'downgrade',
    'renewal',
    'cancellation'
);
 
CREATE TYPE order_status AS ENUM (
    'pending',
    'processing',
    'completed',
    'failed',
    'cancelled'
);
 
CREATE TYPE payment_status AS ENUM (
    'pending',
    'paid',
    'failed',
    'refunded'
);
 
CREATE TYPE tool_call_status AS ENUM (
    'success',
    'failed',
    'pending'
);
 
 
-- TABLES --

CREATE TABLE customers(
         id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 name             VARCHAR,
		 email            VARCHAR UNIQUE,
		 company          VARCHAR,
		 Phone            VARCHAR,
		 preferences      JSONB,
		 created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
		 updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE plans(
         id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 vendor           vendor_name NOT NULL,
		 plan_name        VARCHAR NOT NULL,
		 plan_tier        VARCHAR,
		 sku_code         VARCHAR UNIQUE,
		 price_monthly    DECIMAL,
		 price_annual     DECIMAL,
		 max_users        INTEGER,
		 features         JSONB,
		 upgrade_paths    JSONB,
		 is_active        BOOLEAN NOT NULL DEFAULT TRUE,
		 updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE subscriptions(
         id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 customer_id      UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
		 plan_id          UUID NOT NULL REFERENCES plans(id) ON DELETE RESTRICT,
		 vendor           vendor_name,
         status           subscription_status,
         seat_count       INTEGER,
         seats_used       INTEGER,
         billing_cycle    billing_cycle,
         renewal_date     DATE,
         start_date       DATE,
         auto_renew       BOOLEAN,
         metadata         JSONB,
         created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
         updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE orders(
         id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 customer_id              UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
		 subscription_id          UUID NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
		 target_plan_id           UUID NOT NULL REFERENCES plans(id) ON DELETE RESTRICT,
		 order_type               order_type,
		 status	                  order_status,
		 amount                   DECIMAL,
		 currency                 VARCHAR,
		 stripe_session_id        VARCHAR,
		 stripe_payment_intent    VARCHAR,
		 order_details            JSONB,
		 created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
		 updated_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE payments (
         id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
         order_id                UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
         stripe_payment_id       VARCHAR,
         status                  payment_status,
         amount                  DECIMAL,
         currency                VARCHAR,
         payment_method          VARCHAR,
         receipt_url             TEXT,
         paid_at                 TIMESTAMPTZ,
         created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE conversations(
         id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 customer_id             UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
		 tavus_conversation_id   VARCHAR,
		 persona_id              VARCHAR,
		 status                  conversation_status,
		 duration_seconds        INTEGER,
		 context_snapshot        JSONB,
		 started_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
		 ended_at                TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE transcripts(
         id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 conversation_id        UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, 
		 messages               JSONB,
		 summary                TEXT,
		 action_items           JSONB,
		 created_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE tool_calls(
         id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 conversation_id        UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
		 tool_name              VARCHAR,
		 arguments              JSONB,
		 result                 JSONB,
		 status                 tool_call_status,
		 called_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE verification_challenge(
         id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 customer_id            UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
		 channel                VARCHAR,
		 code_hash              VARCHAR,
		 expires_at             TIMESTAMPTZ NOT NULL,
		 attempts               INTEGER,
		 verified_at            TIMESTAMPTZ
);

CREATE TABLE audit_log(
         id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
		 actor                  VARCHAR,
		 action                 VARCHAR,
		 entity                 VARCHAR,
		 entity_id              UUID,
		 metadata               JSONB,
		 created_at             TIMESTAMPTZ
);

-- INDEXES --

CREATE INDEX idx_subscription_customer ON subscriptions(customer_id);
CREATE INDEX idx_subscription_plan ON subscriptions(plan_id);
CREATE INDEX idx_subscription_vendor ON subscriptions(vendor);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_order_subscription ON orders(subscription_id);
CREATE INDEX idx_payments_order ON payments(order_id);
CREATE INDEX idx_conversation_customer ON conversations(customer_id);
CREATE INDEX idx_transcripts_conv ON transcripts(conversation_id);
CREATE INDEX idx_tool_calls_conv ON tool_calls(conversation_id);
CREATE INDEX idx_plans_vendor ON plans(vendor);
CREATE INDEX idx_verify_customer ON verification_challenge(customer_id);

-- Triggers -- 

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_customers_updated BEFORE UPDATE ON customers
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_plans_updated BEFORE UPDATE ON plans
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_subscriptions_updated BEFORE UPDATE ON subscriptions
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

INSERT INTO plans (vendor, plan_name, plan_tier, sku_code, price_monthly, price_annual, max_users, features, upgrade_paths) VALUES
 
('adobe', 'Creative Cloud All Apps', 'teams', 'CC_ALL_APPS_TEAMS',
    84.99, 899.88, NULL,
    '{"apps": ["Photoshop", "Illustrator", "Premiere Pro", "After Effects", "InDesign", "XD", "Acrobat Pro"], "storage": "1TB", "support": "24/7"}',
    '{"upgrade_to": ["enterprise_etla"]}'
),
 
('adobe', 'Creative Cloud All Apps', 'individual', 'CC_ALL_APPS_IND',
    59.99, 599.88, 1,
    '{"apps": ["Photoshop", "Illustrator", "Premiere Pro", "After Effects", "InDesign", "XD"], "storage": "100GB", "support": "standard"}',
    '{"upgrade_to": ["CC_ALL_APPS_TEAMS"]}'
),
 
('adobe', 'Acrobat Pro', 'teams', 'ACROBAT_PRO_TEAMS',
    23.99, 239.88, NULL,
    '{"apps": ["Acrobat Pro"], "features": ["PDF edit", "eSign", "OCR", "redact"], "storage": "100GB"}',
    '{"upgrade_to": ["CC_ALL_APPS_TEAMS"]}'
),
 
('adobe', 'Acrobat Standard', 'individual', 'ACROBAT_STD',
    12.99, 155.88, 1,
    '{"apps": ["Acrobat Standard"], "features": ["PDF edit", "basic eSign"], "storage": "2GB"}',
    '{"upgrade_to": ["ACROBAT_PRO_TEAMS"]}'
),
 
('adobe', 'Premiere Pro', 'individual', 'PREMIERE_PRO',
    54.99, 599.88, 1,
    '{"apps": ["Premiere Pro"], "features": ["video editing", "color grading", "audio tools"], "storage": "100GB"}',
    '{"upgrade_to": ["CC_ALL_APPS_TEAMS"]}'
),
 
('adobe', 'Photoshop', 'individual', 'PHOTOSHOP',
    22.99, 263.88, 1,
    '{"apps": ["Photoshop"], "features": ["photo editing", "compositing", "AI tools"], "storage": "100GB"}',
    '{"upgrade_to": ["CC_ALL_APPS_TEAMS"]}'
),
 
-- MICROSOFT 365 BUSINESS PLANS
('microsoft', 'Microsoft 365 Business Basic', 'business_basic', 'M365_BUS_BASIC',
    6.00, 60.00, 300,
    '{"apps": ["Teams", "Exchange", "SharePoint", "OneDrive"], "storage": "1TB OneDrive", "email": true, "desktop_apps": false, "support": "standard"}',
    '{"upgrade_to": ["M365_BUS_STD", "M365_BUS_PREM"]}'
),
 
('microsoft', 'Microsoft 365 Business Standard', 'business_standard', 'M365_BUS_STD',
    12.50, 150.00, 300,
    '{"apps": ["Teams", "Exchange", "SharePoint", "OneDrive", "Word", "Excel", "PowerPoint", "Outlook", "Access"], "storage": "1TB OneDrive", "email": true, "desktop_apps": true, "webinars": true, "support": "standard"}',
    '{"upgrade_to": ["M365_BUS_PREM"]}'
),
 
('microsoft', 'Microsoft 365 Business Premium', 'business_premium', 'M365_BUS_PREM',
    22.00, 264.00, 300,
    '{"apps": ["Teams", "Exchange", "SharePoint", "OneDrive", "Word", "Excel", "PowerPoint", "Outlook", "Access", "Intune", "Azure AD Premium"], "storage": "1TB OneDrive", "email": true, "desktop_apps": true, "advanced_security": true, "device_management": true, "support": "priority"}',
    '{"upgrade_to": []}'
);

INSERT INTO customers (id, name, email, company, phone, preferences) VALUES
('James Anderson',   'james.anderson@techcorp.com',    'TechCorp Inc',        '+91-9876543210', '{"contact_method": "email", "timezone": "Asia/Kolkata"}'),
('Priya Sharma',     'priya.sharma@designhub.com',     'DesignHub Studio',    '+91-9876543210',  '{"contact_method": "phone", "timezone": "Asia/Kolkata"}'),
('Carlos Mendez',    'carlos.mendez@mediavision.com',  'MediaVision Ltd',     '+91-9876543210', '{"contact_method": "email", "timezone": "Asia/Kolkata"}'),
('Sarah Williams',   'sarah.w@legaledge.com',          'LegalEdge Partners',  '+91-9876543210', '{"contact_method": "email", "timezone": "Asia/Kolkata"}'),
('Shahid Afridi',   'ahmed.alfarsi@globalops.ae',     'GlobalOps UAE',       '+91-9876543210','{"contact_method": "phone", "timezone": "Asia/Kolkata"}'),
('Shane Watson',       'emily.chen@brightmedia.co',      'Bright Media Co',     '+91-9876543210', '{"contact_method": "email", "timezone": "Asia/Kolkata"}'),
('Brien Lara',    'liam.obrien@irishdev.ie',        'IrishDev Solutions',  '+91-9876543210','{"contact_method": "email", "timezone": "Asia/Kolkata"}'),
('Yuki Tana',      'yuki.tanaka@tokyocreative.jp',   'Tokyo Creative',      '+91-9876543210', '{"contact_method": "email", "timezone": "Asia/Kolkata"}'),
('Fatima Nkosi',     'fatima.nkosi@capetown-mkt.co.za','CapeTown Marketing',  '+91-9876543210', '{"contact_method": "phone", "timezone": "Asia/Kolkata"}'),
('Robert Dupont',    'robert.dupont@parisdesign.fr',   'Paris Design Group',  '+91-9876543210','{"contact_method": "email", "timezone": "Asia/Kolkata"}');

INSERT INTO subscriptions (id, customer_id, plan_id, vendor, status, seat_count, seats_used, billing_cycle, renewal_date, start_date, auto_renew, metadata) VALUES
 
('b2000000-0000-0000-0000-000000000001',
 'a1000000-0000-0000-0000-000000000001',
 (SELECT id FROM plans WHERE sku_code = 'CC_ALL_APPS_TEAMS'),
 'adobe', 'active', 20, 18, 'annual', '2025-09-15', '2024-09-15', TRUE,
 '{"notes": "Renewed last year, happy with service"}'),
 
('b2000000-0000-0000-0000-000000000002',
 'a1000000-0000-0000-0000-000000000002',
 (SELECT id FROM plans WHERE sku_code = 'CC_ALL_APPS_IND'),
 'adobe', 'active', 5, 5, 'monthly', '2025-07-01', '2024-07-01', TRUE,
 '{"notes": "Designer team, needs upgrade to teams plan"}'),
 
('b2000000-0000-0000-0000-000000000003',
 'a1000000-0000-0000-0000-000000000003',
 (SELECT id FROM plans WHERE sku_code = 'PREMIERE_PRO'),
 'adobe', 'active', 8, 6, 'annual', '2025-08-20', '2024-08-20', FALSE,
 '{"notes": "Video production house, considering All Apps"}'),
 
('b2000000-0000-0000-0000-000000000004',
 'a1000000-0000-0000-0000-000000000004',
 (SELECT id FROM plans WHERE sku_code = 'ACROBAT_PRO_TEAMS'),
 'adobe', 'active', 15, 10, 'annual', '2025-11-30', '2024-11-30', TRUE,
 '{"notes": "Law firm, heavy PDF usage, 5 shelfware seats"}'),
 
('b2000000-0000-0000-0000-000000000005',
 'a1000000-0000-0000-0000-000000000005',
 (SELECT id FROM plans WHERE sku_code = 'CC_ALL_APPS_TEAMS'),
 'adobe', 'past_due', 30, 28, 'annual', '2025-06-01', '2024-06-01', FALSE,
 '{"notes": "Payment overdue, follow up needed"}'),
 
('b2000000-0000-0000-0000-000000000006',
 'a1000000-0000-0000-0000-000000000006',
 (SELECT id FROM plans WHERE sku_code = 'M365_BUS_STD'),
 'microsoft', 'active', 25, 24, 'annual', '2025-10-10', '2024-10-10', TRUE,
 '{"notes": "Marketing agency, considering Premium for security"}'),
 
('b2000000-0000-0000-0000-000000000007',
 'a1000000-0000-0000-0000-000000000007',
 (SELECT id FROM plans WHERE sku_code = 'M365_BUS_BASIC'),
 'microsoft', 'active', 10, 7, 'monthly', '2025-07-15', '2024-07-15', TRUE,
 '{"notes": "Small dev team, likely needs Standard for desktop apps"}'),
 
('b2000000-0000-0000-0000-000000000008',
 'a1000000-0000-0000-0000-000000000008',
 (SELECT id FROM plans WHERE sku_code = 'M365_BUS_PREM'),
 'microsoft', 'active', 50, 50, 'annual', '2025-12-01', '2024-12-01', TRUE,
 '{"notes": "Enterprise level, fully utilised, happy customer"}'),
 
('b2000000-0000-0000-0000-000000000009',
 'a1000000-0000-0000-0000-000000000009',
 (SELECT id FROM plans WHERE sku_code = 'M365_BUS_STD'),
 'microsoft', 'trialing', 15, 8, 'monthly', '2025-07-30', '2025-06-30', FALSE,
 '{"notes": "On trial, needs conversion push"}'),
 
('b2000000-0000-0000-0000-000000000010',
 'a1000000-0000-0000-0000-000000000010',
 (SELECT id FROM plans WHERE sku_code = 'PHOTOSHOP'),
 'adobe', 'cancelled', 3, 0, 'monthly', '2025-05-01', '2024-05-01', FALSE,
 '{"notes": "Cancelled — budget cut, re-engage opportunity"}');


 INSERT INTO orders (id, customer_id, subscription_id, target_plan_id, order_type, status, amount, currency, stripe_session_id, stripe_payment_intent, order_details) VALUES
 
('c3000000-0000-0000-0000-000000000001',
 'a1000000-0000-0000-0000-000000000001',
 'b2000000-0000-0000-0000-000000000001',
 (SELECT id FROM plans WHERE sku_code = 'CC_ALL_APPS_TEAMS'),
 'renewal', 'completed', 16197.84, 'USD', 'cs_live_001', 'pi_live_001',
 '{"seats": 20, "term": "annual", "discount": "0%"}'),
 
('c3000000-0000-0000-0000-000000000002',
 'a1000000-0000-0000-0000-000000000002',
 'b2000000-0000-0000-0000-000000000002',
 (SELECT id FROM plans WHERE sku_code = 'CC_ALL_APPS_TEAMS'),
 'upgrade', 'pending', 5099.40, 'USD', 'cs_live_002', 'pi_live_002',
 '{"seats": 5, "reason": "team growth", "from_plan": "CC_ALL_APPS_IND"}'),
 
('c3000000-0000-0000-0000-000000000003',
 'a1000000-0000-0000-0000-000000000003',
 'b2000000-0000-0000-0000-000000000003',
 (SELECT id FROM plans WHERE sku_code = 'CC_ALL_APPS_TEAMS'),
 'upgrade', 'processing', 7199.04, 'USD', 'cs_live_003', 'pi_live_003',
 '{"seats": 8, "reason": "needs full suite"}'),
 
('c3000000-0000-0000-0000-000000000004',
 'a1000000-0000-0000-0000-000000000004',
 'b2000000-0000-0000-0000-000000000004',
 (SELECT id FROM plans WHERE sku_code = 'ACROBAT_PRO_TEAMS'),
 'renewal', 'completed', 3597.60, 'USD', 'cs_live_004', 'pi_live_004',
 '{"seats": 15, "shelfware_removed": 5}'),
 
('c3000000-0000-0000-0000-000000000005',
 'a1000000-0000-0000-0000-000000000005',
 'b2000000-0000-0000-0000-000000000005',
 (SELECT id FROM plans WHERE sku_code = 'CC_ALL_APPS_TEAMS'),
 'renewal', 'failed', 25496.40, 'USD', 'cs_live_005', 'pi_live_005',
 '{"reason": "payment_failed", "retry_count": 2}'),
 
('c3000000-0000-0000-0000-000000000006',
 'a1000000-0000-0000-0000-000000000006',
 'b2000000-0000-0000-0000-000000000006',
 (SELECT id FROM plans WHERE sku_code = 'M365_BUS_PREM'),
 'upgrade', 'pending', 6600.00, 'USD', 'cs_live_006', 'pi_live_006',
 '{"seats": 25, "reason": "needs advanced security"}'),
 
('c3000000-0000-0000-0000-000000000007',
 'a1000000-0000-0000-0000-000000000007',
 'b2000000-0000-0000-0000-000000000007',
 (SELECT id FROM plans WHERE sku_code = 'M365_BUS_STD'),
 'upgrade', 'completed', 1500.00, 'USD', 'cs_live_007', 'pi_live_007',
 '{"seats": 10, "reason": "needs desktop apps"}'),
 
('c3000000-0000-0000-0000-000000000008',
 'a1000000-0000-0000-0000-000000000008',
 'b2000000-0000-0000-0000-000000000008',
 (SELECT id FROM plans WHERE sku_code = 'M365_BUS_PREM'),
 'renewal', 'completed', 13200.00, 'USD', 'cs_live_008', 'pi_live_008',
 '{"seats": 50, "discount": "5%"}'),
 
('c3000000-0000-0000-0000-000000000009',
 'a1000000-0000-0000-0000-000000000009',
 'b2000000-0000-0000-0000-000000000009',
 (SELECT id FROM plans WHERE sku_code = 'M365_BUS_STD'),
 'new', 'pending', 1800.00, 'USD', 'cs_live_009', 'pi_live_009',
 '{"seats": 15, "trial_conversion": true}'),
 
('c3000000-0000-0000-0000-000000000010',
 'a1000000-0000-0000-0000-000000000010',
 'b2000000-0000-0000-0000-000000000010',
 (SELECT id FROM plans WHERE sku_code = 'CC_ALL_APPS_TEAMS'),
 'new', 'cancelled', 2699.64, 'USD', 'cs_live_010', 'pi_live_010',
 '{"reason": "customer_changed_mind"}');


 INSERT INTO payments (id, order_id, stripe_payment_id, status, amount, currency, payment_method, receipt_url, paid_at) VALUES
 
('d4000000-0000-0000-0000-000000000001', 'c3000000-0000-0000-0000-000000000001', 'py_001', 'paid',    16197.84, 'USD', 'card', 'https://receipts.stripe.com/001', now() - INTERVAL '30 days'),
('d4000000-0000-0000-0000-000000000002', 'c3000000-0000-0000-0000-000000000002', 'py_002', 'pending',  5099.40, 'USD', 'card', NULL, NULL),
('d4000000-0000-0000-0000-000000000003', 'c3000000-0000-0000-0000-000000000003', 'py_003', 'pending',  7199.04, 'USD', 'bank_transfer', NULL, NULL),
('d4000000-0000-0000-0000-000000000004', 'c3000000-0000-0000-0000-000000000004', 'py_004', 'paid',     3597.60, 'USD', 'card', 'https://receipts.stripe.com/004', now() - INTERVAL '10 days'),
('d4000000-0000-0000-0000-000000000005', 'c3000000-0000-0000-0000-000000000005', 'py_005', 'failed',  25496.40, 'USD', 'card', NULL, NULL),
('d4000000-0000-0000-0000-000000000006', 'c3000000-0000-0000-0000-000000000006', 'py_006', 'pending',  6600.00, 'USD', 'card', NULL, NULL),
('d4000000-0000-0000-0000-000000000007', 'c3000000-0000-0000-0000-000000000007', 'py_007', 'paid',     1500.00, 'USD', 'card', 'https://receipts.stripe.com/007', now() - INTERVAL '5 days'),
('d4000000-0000-0000-0000-000000000008', 'c3000000-0000-0000-0000-000000000008', 'py_008', 'paid',    13200.00, 'USD', 'bank_transfer', 'https://receipts.stripe.com/008', now() - INTERVAL '60 days'),
('d4000000-0000-0000-0000-000000000009', 'c3000000-0000-0000-0000-000000000009', 'py_009', 'pending',  1800.00, 'USD', 'card', NULL, NULL),
('d4000000-0000-0000-0000-000000000010', 'c3000000-0000-0000-0000-000000000010', 'py_010', 'refunded', 2699.64, 'USD', 'card', 'https://receipts.stripe.com/010', now() - INTERVAL '15 days');

