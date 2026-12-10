-- =====================================================================
-- KİBU — SQLite database schema
-- ---------------------------------------------------------------------
-- Every table uses "CREATE TABLE IF NOT EXISTS", so running this file
-- again is safe: existing data is NOT deleted.
-- Foreign keys are enforced because db.py runs "PRAGMA foreign_keys = ON"
-- on every connection (SQLite turns them off by default).
-- =====================================================================

-- 1) users: one row per account (both job seekers and employers).
--    Passwords are NEVER stored; only a salted hash (werkzeug/scrypt).
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('seeker', 'employer')),
    created_at    TEXT    NOT NULL
);

-- 2) seeker_profiles: 1-to-1 with users (only for role = 'seeker').
--    user_id is both the primary key and a foreign key.
CREATE TABLE IF NOT EXISTS seeker_profiles (
    user_id          INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    full_name        TEXT NOT NULL,
    location         TEXT NOT NULL DEFAULT '',
    skills           TEXT NOT NULL DEFAULT '',
    bio              TEXT NOT NULL DEFAULT '',
    phone            TEXT NOT NULL DEFAULT '',
    cv_stored_name   TEXT,            -- random file name on disk (uuid.pdf)
    cv_original_name TEXT             -- sanitized original name, for display
);

-- 3) employer_profiles: 1-to-1 with users (only for role = 'employer').
CREATE TABLE IF NOT EXISTS employer_profiles (
    user_id      INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    company_name TEXT NOT NULL,
    location     TEXT NOT NULL DEFAULT '',
    description  TEXT NOT NULL DEFAULT '',
    phone        TEXT NOT NULL DEFAULT '',
    website      TEXT NOT NULL DEFAULT ''
);

-- 4) jobs: one employer (users.id) has MANY jobs (1-to-many).
CREATE TABLE IF NOT EXISTS jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    employer_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title           TEXT    NOT NULL,
    company_name    TEXT    NOT NULL,
    location        TEXT    NOT NULL,
    employment_type TEXT    NOT NULL
                    CHECK (employment_type IN ('full_time', 'part_time', 'internship', 'contract')),
    salary          TEXT    NOT NULL DEFAULT '',
    description     TEXT    NOT NULL,
    tags            TEXT    NOT NULL DEFAULT '',   -- comma separated, e.g. "Turizm, İngilizce"
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at      TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_employer ON jobs(employer_id);
CREATE INDEX IF NOT EXISTS idx_jobs_active   ON jobs(is_active, created_at);

-- 5) applications: the link between a job and a job seeker.
--    A job has MANY applications; a seeker has MANY applications.
--    UNIQUE(job_id, applicant_id) makes duplicate applications impossible
--    even if the Python check is bypassed.
CREATE TABLE IF NOT EXISTS applications (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id       INTEGER NOT NULL REFERENCES jobs(id)  ON DELETE CASCADE,
    applicant_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    note         TEXT    NOT NULL DEFAULT '',
    status       TEXT    NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'under_review', 'interview', 'accepted', 'rejected', 'withdrawn')),
    created_at   TEXT    NOT NULL,
    updated_at   TEXT    NOT NULL,
    UNIQUE (job_id, applicant_id)
);
CREATE INDEX IF NOT EXISTS idx_applications_applicant ON applications(applicant_id);
CREATE INDEX IF NOT EXISTS idx_applications_job       ON applications(job_id);

-- 6) messages: every message belongs to ONE application (the conversation).
--    sender_id / recipient_id identify the two participants.
CREATE TABLE IF NOT EXISTS messages (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    sender_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    recipient_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body           TEXT    NOT NULL CHECK (length(body) BETWEEN 1 AND 2000),
    is_read        INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_application ON messages(application_id, created_at);
CREATE INDEX IF NOT EXISTS idx_messages_unread      ON messages(recipient_id, is_read);

-- 7) interviews: an application can have one or more interview proposals.
CREATE TABLE IF NOT EXISTS interviews (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    scheduled_at   TEXT    NOT NULL,              -- "YYYY-MM-DD HH:MM"
    mode           TEXT    NOT NULL CHECK (mode IN ('in_person', 'online', 'phone')),
    location       TEXT    NOT NULL DEFAULT '',   -- address or meeting link
    notes          TEXT    NOT NULL DEFAULT '',
    status         TEXT    NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'cancelled')),
    -- the applicant's answer: confirm the time or say it does not suit them
    applicant_response TEXT NOT NULL DEFAULT 'pending'
                   CHECK (applicant_response IN ('pending', 'accepted', 'declined')),
    created_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_interviews_application ON interviews(application_id);

-- Short-lived WebRTC signaling state, one browser per participant.
CREATE TABLE IF NOT EXISTS interview_video_peers (
    interview_id INTEGER NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token TEXT NOT NULL,
    seen_at INTEGER NOT NULL,
    peer_token TEXT,
    sdp TEXT,
    PRIMARY KEY (interview_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_interview_video_seen ON interview_video_peers(seen_at);

-- 8) notifications: short in-app alerts ("Your status changed", "New interview").
CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message    TEXT    NOT NULL,
    link       TEXT    NOT NULL DEFAULT '',
    is_read    INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read);
