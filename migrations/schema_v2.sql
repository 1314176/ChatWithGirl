PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA busy_timeout = 5000;

CREATE TABLE owner_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    public_id TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL DEFAULT '我',
    style_summary TEXT NOT NULL DEFAULT '',
    style_rules_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    alias TEXT,
    notes TEXT NOT NULL DEFAULT '',
    relationship_stage TEXT NOT NULL DEFAULT 'unknown'
      CHECK (relationship_stage IN ('unknown','stranger','new_contact','familiar','mutual_interest','dating','stable')),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0,1)),
    deleted_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    contact_id INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'manual'
      CHECK (source IN ('manual','clipboard','screenshot','import')),
    started_at TEXT,
    last_message_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE
);

CREATE INDEX idx_conversations_contact_time
ON conversations(contact_id, last_message_at DESC);

CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    conversation_id INTEGER NOT NULL,
    sender_type TEXT NOT NULL CHECK (sender_type IN ('owner','contact','system')),
    content TEXT NOT NULL,
    content_type TEXT NOT NULL DEFAULT 'text'
      CHECK (content_type IN ('text','image','voice_transcript','system_note')),
    sent_at TEXT,
    source TEXT NOT NULL DEFAULT 'manual',
    raw_hash TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX idx_messages_dedupe
ON messages(conversation_id, raw_hash)
WHERE raw_hash IS NOT NULL;

CREATE INDEX idx_messages_conversation_time
ON messages(conversation_id, sent_at, id);

CREATE VIRTUAL TABLE messages_fts USING fts5(
    content,
    content='messages',
    content_rowid='id',
    tokenize='unicode61'
);

CREATE TRIGGER messages_ai AFTER INSERT ON messages BEGIN
  INSERT INTO messages_fts(rowid, content) VALUES (new.id, new.content);
END;

CREATE TRIGGER messages_ad AFTER DELETE ON messages BEGIN
  INSERT INTO messages_fts(messages_fts, rowid, content)
  VALUES ('delete', old.id, old.content);
END;

CREATE TRIGGER messages_au AFTER UPDATE OF content ON messages BEGIN
  INSERT INTO messages_fts(messages_fts, rowid, content)
  VALUES ('delete', old.id, old.content);
  INSERT INTO messages_fts(rowid, content) VALUES (new.id, new.content);
END;

CREATE TABLE contact_memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    contact_id INTEGER NOT NULL,
    memory_type TEXT NOT NULL
      CHECK (memory_type IN ('fact','preference','event','topic','boundary','relationship_note')),
    memory_key TEXT NOT NULL,
    memory_value TEXT NOT NULL,
    confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    source_message_id INTEGER,
    status TEXT NOT NULL DEFAULT 'active'
      CHECK (status IN ('active','superseded','deleted')),
    valid_from TEXT,
    valid_to TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE,
    FOREIGN KEY (source_message_id) REFERENCES messages(id) ON DELETE SET NULL
);

CREATE INDEX idx_contact_memories_lookup
ON contact_memories(contact_id, status, memory_type);

CREATE TABLE relationship_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    contact_id INTEGER NOT NULL,
    stage TEXT NOT NULL,
    contact_initiative INTEGER CHECK (contact_initiative BETWEEN 0 AND 100),
    owner_initiative INTEGER CHECK (owner_initiative BETWEEN 0 AND 100),
    warmth INTEGER CHECK (warmth BETWEEN 0 AND 100),
    reciprocity INTEGER CHECK (reciprocity BETWEEN 0 AND 100),
    summary TEXT NOT NULL DEFAULT '',
    evidence_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE
);

CREATE INDEX idx_relationship_contact_time
ON relationship_snapshots(contact_id, created_at DESC);

CREATE TABLE style_examples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    contact_id INTEGER,
    source_message_id INTEGER,
    scene_tag TEXT NOT NULL DEFAULT 'general',
    owner_text TEXT NOT NULL,
    context_summary TEXT NOT NULL DEFAULT '',
    quality_score INTEGER NOT NULL DEFAULT 3 CHECK (quality_score BETWEEN 1 AND 5),
    source_type TEXT NOT NULL DEFAULT 'historical'
      CHECK (source_type IN ('historical','edit_then_copy','manual','pinned')),
    is_pinned INTEGER NOT NULL DEFAULT 0 CHECK (is_pinned IN (0,1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE,
    FOREIGN KEY (source_message_id) REFERENCES messages(id) ON DELETE SET NULL
);

CREATE INDEX idx_style_examples_lookup
ON style_examples(contact_id, scene_tag, quality_score DESC, is_pinned DESC);

CREATE TABLE prompt_releases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    release_name TEXT NOT NULL UNIQUE,
    manifest_json TEXT NOT NULL,
    checksum TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0,1)),
    created_at TEXT NOT NULL
);

CREATE TABLE analysis_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    trigger_message_id INTEGER NOT NULL,
    prompt_release_id INTEGER NOT NULL,
    model_name TEXT NOT NULL,
    analysis_json TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (trigger_message_id) REFERENCES messages(id) ON DELETE CASCADE,
    FOREIGN KEY (prompt_release_id) REFERENCES prompt_releases(id)
);

CREATE TABLE generation_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    trace_id TEXT NOT NULL UNIQUE,
    contact_id INTEGER NOT NULL,
    conversation_id INTEGER NOT NULL,
    trigger_message_id INTEGER,
    analysis_id INTEGER,
    prompt_release_id INTEGER NOT NULL,
    provider_name TEXT NOT NULL,
    model_name TEXT NOT NULL,
    context_fingerprint TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('preparing','running','success','failed','cancelled')),
    error_code TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT,
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    FOREIGN KEY (trigger_message_id) REFERENCES messages(id) ON DELETE SET NULL,
    FOREIGN KEY (analysis_id) REFERENCES analysis_results(id) ON DELETE SET NULL,
    FOREIGN KEY (prompt_release_id) REFERENCES prompt_releases(id)
);

CREATE INDEX idx_generation_contact_time
ON generation_sessions(contact_id, created_at DESC);

CREATE TABLE reply_candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    generation_session_id INTEGER NOT NULL,
    rank_no INTEGER NOT NULL CHECK (rank_no BETWEEN 1 AND 5),
    tone TEXT NOT NULL,
    reply_text TEXT NOT NULL,
    human_score INTEGER CHECK (human_score BETWEEN 0 AND 100),
    style_match INTEGER CHECK (style_match BETWEEN 0 AND 100),
    risk_flags_json TEXT NOT NULL DEFAULT '[]',
    is_selected INTEGER NOT NULL DEFAULT 0 CHECK (is_selected IN (0,1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (generation_session_id) REFERENCES generation_sessions(id) ON DELETE CASCADE,
    UNIQUE(generation_session_id, rank_no)
);

CREATE TABLE feedback_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    candidate_id INTEGER,
    contact_id INTEGER NOT NULL,
    event_type TEXT NOT NULL
      CHECK (event_type IN ('copy','select','edit_then_copy','dislike','regenerate','manual_reply')),
    reason_code TEXT,
    original_text TEXT,
    final_text TEXT,
    feedback_note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (candidate_id) REFERENCES reply_candidates(id) ON DELETE SET NULL,
    FOREIGN KEY (contact_id) REFERENCES contacts(id) ON DELETE CASCADE
);

CREATE INDEX idx_feedback_contact_time
ON feedback_events(contact_id, created_at DESC);

CREATE TABLE llm_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    trace_id TEXT NOT NULL,
    request_type TEXT NOT NULL,
    provider_name TEXT NOT NULL,
    model_name TEXT NOT NULL,
    prompt_release_name TEXT NOT NULL,
    context_fingerprint TEXT,
    status TEXT NOT NULL CHECK (status IN ('success','failed','cancelled')),
    retry_count INTEGER NOT NULL DEFAULT 0,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cache_hit_tokens INTEGER NOT NULL DEFAULT 0,
    cache_miss_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER,
    provider_request_id TEXT,
    error_code TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX idx_llm_requests_time
ON llm_requests(created_at DESC, request_type);

CREATE TABLE audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    entity_type TEXT,
    entity_public_id TEXT,
    trace_id TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX idx_audit_events_time
ON audit_events(created_at DESC, event_type);

CREATE TABLE app_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE backup_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    public_id TEXT NOT NULL UNIQUE,
    file_name TEXT NOT NULL,
    schema_revision TEXT NOT NULL,
    app_version TEXT NOT NULL,
    checksum TEXT NOT NULL,
    is_encrypted INTEGER NOT NULL DEFAULT 0 CHECK (is_encrypted IN (0,1)),
    created_at TEXT NOT NULL
);
