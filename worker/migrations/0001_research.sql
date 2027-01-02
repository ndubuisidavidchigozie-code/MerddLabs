PRAGMA foreign_keys = ON;

-- STAGED / UNBOUND: this D1 schema is not used by the production Worker.
-- Production Research synchronization uses the existing SQLite-backed LabRoom Durable Object.
-- Do not configure R2 or bind this database unless the architecture is explicitly changed.

CREATE TABLE IF NOT EXISTS research_documents (
  id TEXT PRIMARY KEY,
  owner_user_id TEXT,
  author_display_name TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL,
  subject TEXT NOT NULL DEFAULT '',
  topic TEXT NOT NULL DEFAULT '',
  abstract TEXT NOT NULL DEFAULT '',
  keywords_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL CHECK (status IN ('Still in Progress','Published')),
  citation_id TEXT UNIQUE,
  current_version INTEGER NOT NULL DEFAULT 0 CHECK (current_version >= 0),
  content_object_key TEXT,
  content_sha256 TEXT,
  content_bytes INTEGER NOT NULL DEFAULT 0 CHECK (content_bytes >= 0),
  content_characters INTEGER NOT NULL DEFAULT 0 CHECK (content_characters >= 0),
  revision INTEGER NOT NULL DEFAULT 0 CHECK (revision >= 0),
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL,
  published_at INTEGER,
  deleted_at INTEGER,
  CHECK (status <> 'Published' OR (length(trim(title)) > 0 AND published_at IS NOT NULL AND citation_id IS NOT NULL))
);

CREATE INDEX IF NOT EXISTS idx_research_documents_status_updated
  ON research_documents(status, deleted_at, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_research_documents_owner_updated
  ON research_documents(owner_user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_research_documents_subject_updated
  ON research_documents(subject, updated_at DESC);

CREATE TABLE IF NOT EXISTS research_document_versions (
  document_id TEXT NOT NULL REFERENCES research_documents(id) ON DELETE RESTRICT,
  version INTEGER NOT NULL CHECK (version > 0),
  object_key TEXT NOT NULL UNIQUE,
  sha256 TEXT NOT NULL,
  byte_size INTEGER NOT NULL CHECK (byte_size >= 0),
  character_count INTEGER NOT NULL CHECK (character_count >= 0),
  content_type TEXT NOT NULL DEFAULT 'application/json',
  created_at INTEGER NOT NULL,
  created_by_user_id TEXT,
  PRIMARY KEY(document_id, version)
);

CREATE INDEX IF NOT EXISTS idx_research_versions_created
  ON research_document_versions(document_id, created_at DESC);

CREATE TABLE IF NOT EXISTS research_attachments (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL REFERENCES research_documents(id) ON DELETE RESTRICT,
  object_key TEXT NOT NULL UNIQUE,
  filename TEXT NOT NULL,
  content_type TEXT NOT NULL,
  byte_size INTEGER NOT NULL CHECK (byte_size >= 0),
  sha256 TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  created_by_user_id TEXT,
  deleted_at INTEGER
);

CREATE INDEX IF NOT EXISTS idx_research_attachments_document
  ON research_attachments(document_id, deleted_at, created_at);

CREATE TABLE IF NOT EXISTS research_sync_events (
  sequence INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id TEXT NOT NULL REFERENCES research_documents(id) ON DELETE RESTRICT,
  revision INTEGER NOT NULL,
  event_type TEXT NOT NULL CHECK (event_type IN ('created','updated','published','attachment_added','deleted')),
  actor_user_id TEXT,
  created_at INTEGER NOT NULL,
  UNIQUE(document_id, revision, event_type)
);

CREATE INDEX IF NOT EXISTS idx_research_sync_events_document
  ON research_sync_events(document_id, sequence DESC);

CREATE TABLE IF NOT EXISTS research_idempotency (
  idempotency_key TEXT PRIMARY KEY,
  request_hash TEXT NOT NULL,
  response_json TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_research_idempotency_expiry
  ON research_idempotency(expires_at);

-- Compatibility layer for the current Research sync client. Mutable manifests stay in D1;
-- immutable manuscript chunks are stored as R2 objects with D1 pointers.
CREATE TABLE IF NOT EXISTS research_sync_records (
  kind TEXT NOT NULL CHECK (kind = 'research'),
  id TEXT NOT NULL,
  json TEXT NOT NULL,
  revision INTEGER NOT NULL CHECK (revision >= 0),
  updated_at INTEGER NOT NULL,
  PRIMARY KEY(kind, id)
);

CREATE TABLE IF NOT EXISTS research_sync_chunks (
  kind TEXT NOT NULL CHECK (kind = 'research-doc'),
  id TEXT NOT NULL,
  object_key TEXT NOT NULL UNIQUE,
  sha256 TEXT NOT NULL,
  byte_size INTEGER NOT NULL CHECK (byte_size >= 0),
  revision INTEGER NOT NULL CHECK (revision > 0),
  updated_at INTEGER NOT NULL,
  PRIMARY KEY(kind, id)
);

CREATE TABLE IF NOT EXISTS research_migrations (
  migration_key TEXT PRIMARY KEY,
  status TEXT NOT NULL CHECK (status IN ('pending','running','complete','failed')),
  cursor INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER NOT NULL,
  error_code TEXT
);
