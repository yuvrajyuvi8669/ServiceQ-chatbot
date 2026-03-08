BEGIN TRANSACTION;
CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS ticket_activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    performed_by INTEGER,
    note TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (ticket_id) REFERENCES tickets(id),
    FOREIGN KEY (performed_by) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_no TEXT UNIQUE,

    subject TEXT NOT NULL,
    description TEXT,

    status TEXT DEFAULT 'open',        -- open, assigned, resolved, closed
    priority TEXT DEFAULT 'medium',

    company_id INTEGER NOT NULL,
    created_by INTEGER NOT NULL,       -- user id (client)

    assigned_to INTEGER,               -- user id (developer)
    assigned_team TEXT,

    -- SLA
    sla_hours INTEGER DEFAULT 24,
    sla_deadline DATETIME,
    sla_breached INTEGER DEFAULT 0,

    -- Lifecycle timestamps
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    assigned_at DATETIME,
    first_response_at DATETIME,
    resolved_at DATETIME,
    closed_at DATETIME,

    FOREIGN KEY (company_id) REFERENCES companies(id),
    FOREIGN KEY (created_by) REFERENCES users(id),
    FOREIGN KEY (assigned_to) REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    username TEXT UNIQUE NOT NULL,      -- login id
    password TEXT NOT NULL,
    name TEXT NOT NULL,

    role TEXT CHECK(role IN ('client','developer','team_lead','manager')) NOT NULL,

    company_id INTEGER,                 -- NULL for internal users
    team_name TEXT,                    -- Payments, Tech etc (internal only)

    is_active INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP, email TEXT,

    FOREIGN KEY (company_id) REFERENCES companies(id)
);
COMMIT;
