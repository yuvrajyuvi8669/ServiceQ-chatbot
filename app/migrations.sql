-- PHASE 1 MIGRATION: Add Escalation, Follow-up, and SLA Enhancements
-- Run this migration on serviceq.db to add new tables and columns

BEGIN TRANSACTION;

-- ============================================================
-- 1. ADD NEW COLUMNS TO TICKETS TABLE
-- ============================================================
-- These columns cannot be added with ALTER TABLE in SQLite if they have constraints,
-- so they need to be added separately or the table needs to be recreated.
-- For now, we'll create a helper table and migrate data if needed.

-- NOTE: In SQLite, you can use ALTER TABLE to add columns if they have DEFAULT values
-- Alter tickets table to add new columns
ALTER TABLE tickets ADD COLUMN severity TEXT DEFAULT 'medium' CHECK(severity IN ('critical','high','medium','low'));
ALTER TABLE tickets ADD COLUMN category TEXT DEFAULT 'other' CHECK(category IN ('network','hardware','software','account','other'));
ALTER TABLE tickets ADD COLUMN escalation_level INTEGER DEFAULT 0;  -- 0=none, 1=support, 2=lead, 3=manager, 4=director
ALTER TABLE tickets ADD COLUMN escalated_to INTEGER;  -- FK to users table
ALTER TABLE tickets ADD COLUMN escalation_reason TEXT;
ALTER TABLE tickets ADD COLUMN escalated_at DATETIME;
ALTER TABLE tickets ADD COLUMN satisfaction_score INTEGER CHECK(satisfaction_score >= 1 AND satisfaction_score <= 5);
ALTER TABLE tickets ADD COLUMN satisfaction_feedback TEXT;
ALTER TABLE tickets ADD COLUMN impact_count INTEGER DEFAULT 1;  -- affected users/systems

-- Add foreign key constraint for escalated_to
-- Note: SQLite doesn't support ALTER TABLE ADD CONSTRAINT, this is a limitation
-- FOREIGN KEY (escalated_to) REFERENCES users(id)

-- ============================================================
-- 2. CREATE TICKET_ESCALATIONS TABLE (Audit Trail)
-- ============================================================
CREATE TABLE IF NOT EXISTS ticket_escalations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL,
    from_user_id INTEGER,              -- who escalated
    to_user_id INTEGER NOT NULL,       -- escalation target
    escalation_level INTEGER NOT NULL, -- 1, 2, 3, 4
    reason TEXT NOT NULL,
    status TEXT DEFAULT 'pending' CHECK(status IN ('pending','accepted','rejected','in_progress','resolved')),
    notes TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    responded_at DATETIME,
    resolved_at DATETIME,
    
    FOREIGN KEY (ticket_id) REFERENCES tickets(id),
    FOREIGN KEY (from_user_id) REFERENCES users(id),
    FOREIGN KEY (to_user_id) REFERENCES users(id)
);

-- ============================================================
-- 3. CREATE TICKET_FOLLOWUPS TABLE (Follow-up Scheduling & Tracking)
-- ============================================================
CREATE TABLE IF NOT EXISTS ticket_followups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL,
    scheduled_for DATETIME NOT NULL,
    followup_type TEXT NOT NULL CHECK(followup_type IN ('reminder','satisfaction_check','progress_update','escalation_check')),
    status TEXT DEFAULT 'pending' CHECK(status IN ('pending','completed','skipped','cancelled')),
    created_by INTEGER NOT NULL,
    notes TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME,
    
    FOREIGN KEY (ticket_id) REFERENCES tickets(id),
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- ============================================================
-- 4. CREATE TICKET_RELATIONS TABLE (Link Related Tickets)
-- ============================================================
CREATE TABLE IF NOT EXISTS ticket_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id_parent INTEGER NOT NULL,
    ticket_id_related INTEGER NOT NULL,
    relation_type TEXT NOT NULL CHECK(relation_type IN ('duplicate','blocked_by','related_to','child_of','parent_of')),
    notes TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER,
    
    FOREIGN KEY (ticket_id_parent) REFERENCES tickets(id),
    FOREIGN KEY (ticket_id_related) REFERENCES tickets(id),
    FOREIGN KEY (created_by) REFERENCES users(id),
    UNIQUE(ticket_id_parent, ticket_id_related, relation_type)
);

-- ============================================================
-- 5. CREATE ESCALATION_RULES TABLE (Business Rules Engine)
-- ============================================================
CREATE TABLE IF NOT EXISTS escalation_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_name TEXT NOT NULL,
    trigger_type TEXT NOT NULL CHECK(trigger_type IN ('priority','sla_breach','age_days','manual','category')),
    trigger_value TEXT,  -- e.g., 'critical', '90%', '3', 'network'
    escalate_to_role TEXT NOT NULL CHECK(escalate_to_role IN ('support','team_lead','manager','director')),
    auto_escalate INTEGER DEFAULT 1,
    notify_email INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME,
    is_active INTEGER DEFAULT 1
);

-- ============================================================
-- 6. CREATE USER_EMAILS TABLE (Role-Based Email Routing)
-- ============================================================
CREATE TABLE IF NOT EXISTS user_emails (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    email_type TEXT CHECK(email_type IN ('primary','escalation_lead','escalation_manager')),
    is_primary INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (user_id) REFERENCES users(id),
    UNIQUE(user_id, email)
);

-- ============================================================
-- 7. CREATE EMAIL_TEMPLATES TABLE (Email Content Storage)
-- ============================================================
CREATE TABLE IF NOT EXISTS email_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_name TEXT UNIQUE NOT NULL,
    template_type TEXT NOT NULL CHECK(template_type IN ('ticket_created','ticket_assigned','escalation_alert','sla_warning','ticket_resolved','followup_reminder','report_daily','report_weekly')),
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    variables TEXT,  -- JSON: ["{{ticket_no}}", "{{user_name}}"]
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME
);

-- ============================================================
-- 8. CREATE EMAIL_LOGS TABLE (Audit Trail for Emails)
-- ============================================================
CREATE TABLE IF NOT EXISTS email_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER,
    escalation_id INTEGER,
    recipient_email TEXT NOT NULL,
    recipient_role TEXT,
    email_type TEXT NOT NULL,
    subject TEXT,
    status TEXT DEFAULT 'sent' CHECK(status IN ('sent','failed','bounced','pending')),
    error_message TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    sent_at DATETIME,
    
    FOREIGN KEY (ticket_id) REFERENCES tickets(id),
    FOREIGN KEY (escalation_id) REFERENCES ticket_escalations(id)
);

COMMIT;
