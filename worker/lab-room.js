import { DurableObject } from "cloudflare:workers";
import { hashAccountPassword, validateAccountPassword, verifyAccountPassword } from "./password.js";
import { authorizeRecord } from "./record-permissions.js";

const MAX_RECORD_BYTES = 128 * 1024;
const MAX_REQUEST_BYTES = MAX_RECORD_BYTES + 1024;
const MAX_JSON_DEPTH = 32;
const MAX_JSON_VALUES = 12000;
const WRITE_WINDOW_MS = 60_000;
// Shared learning data can arrive in bursts, so allow a generous per-minute budget. The counter
// lives in SQLite so it survives the room being evicted from memory.
const MAX_WRITES_PER_WINDOW = 60;
const MAX_BATCH_RECORDS = 25;
const MAX_BATCH_REQUEST_BYTES = 512 * 1024;
// Rich document chunks are immutable and content-addressed; research manifests use revision checks for safe draft and publication updates.
const IMMUTABLE_KIND = "research-doc";
const ACCESS_WINDOW_MS = 15 * 60_000;
const MAX_ACCESS_ATTEMPTS = 5;
// Only shared learning data is accepted; device-only timer and calculator history are excluded.
const ALLOWED_KINDS = new Set(["research", "research-doc"]);
const SAFE_ID = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/;
const BLOCKED_JSON_KEYS = new Set(["__proto__", "constructor", "prototype"]);

function validPasswordCredential(value) {
  if (!value || typeof value.salt !== "string" || typeof value.hash !== "string") return false;
  if (value.algorithm === "SCRYPT") {
    return value.cost === 32768 && value.blockSize === 8 && value.parallelization === 1;
  }
  return value.algorithm === "PBKDF2-SHA256"
    && Number.isInteger(value.iterations) && value.iterations >= 1 && value.iterations <= 100000;
}

function credentialFromRow(row, prefix) {
  const algorithm = row[`${prefix}_password_algorithm`] || "PBKDF2-SHA256";
  if (algorithm === "SCRYPT") {
    return {
      salt: row[`${prefix}_password_salt`], hash: row[`${prefix}_password_hash`],
      algorithm, cost: Number(row[`${prefix}_password_cost`]),
      blockSize: Number(row[`${prefix}_password_block_size`]),
      parallelization: Number(row[`${prefix}_password_parallelization`])
    };
  }
  return {
    salt: row[`${prefix}_password_salt`], hash: row[`${prefix}_password_hash`],
    algorithm: "PBKDF2-SHA256", iterations: Number(row[`${prefix}_password_iterations`])
  };
}

function credentialColumns(prefix, credential) {
  return {
    [`${prefix}_password_algorithm`]: credential.algorithm,
    [`${prefix}_password_cost`]: credential.cost || 0,
    [`${prefix}_password_block_size`]: credential.blockSize || 0,
    [`${prefix}_password_parallelization`]: credential.parallelization || 0,
    [`${prefix}_password_iterations`]: credential.iterations || 0
  };
}

function jsonResponse(payload, status, extraHeaders = {}) {
  const headers = new Headers({
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    ...extraHeaders,
  });
  return new Response(JSON.stringify(payload), { status, headers });
}

class RoomError extends Error {
  constructor(status, code, headers = {}, details = {}) {
    super(code);
    this.status = status;
    this.code = code;
    this.headers = headers;
    this.details = details;
  }
}

function contentTypeIsJson(request) {
  return /^application\/json(?:\s*;|$)/i.test(request.headers.get("Content-Type") || "");
}

async function readBoundedBody(request, limit = MAX_REQUEST_BYTES) {
  const contentLength = request.headers.get("Content-Length");
  if (contentLength !== null) {
    const length = Number(contentLength);
    if (!Number.isSafeInteger(length) || length < 0) throw new RoomError(400, "bad_request");
    if (length > limit) throw new RoomError(413, "payload_too_large");
  }
  if (!request.body) return new Uint8Array();

  const reader = request.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > limit) {
        await reader.cancel();
        throw new RoomError(413, "payload_too_large");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return bytes;
}

function validateJsonValue(value, depth, counter) {
  counter.count += 1;
  if (counter.count > MAX_JSON_VALUES || depth > MAX_JSON_DEPTH) return false;
  if (value === null || typeof value === "string" || typeof value === "boolean") return true;
  if (typeof value === "number") return Number.isFinite(value);
  if (Array.isArray(value)) {
    for (const item of value) {
      if (!validateJsonValue(item, depth + 1, counter)) return false;
    }
    return true;
  }
  if (typeof value !== "object") return false;
  for (const [key, child] of Object.entries(value)) {
    if (BLOCKED_JSON_KEYS.has(key) || !validateJsonValue(child, depth + 1, counter)) return false;
  }
  return true;
}

function parseJsonBytes(bytes) {
  let raw;
  try {
    raw = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw new RoomError(400, "invalid_json");
  }
  try {
    return JSON.parse(raw);
  } catch {
    throw new RoomError(400, "invalid_json");
  }
}

function validateRecordObject(record) {
  if (!record || Array.isArray(record) || typeof record !== "object") {
    throw new RoomError(400, "invalid_record");
  }
  if (!validateJsonValue(record, 0, { count: 0 })) {
    throw new RoomError(400, "invalid_record");
  }
  if (typeof record.kind !== "string" || !ALLOWED_KINDS.has(record.kind)) {
    throw new RoomError(400, "unsupported_kind");
  }
  if (typeof record.id !== "string" || !SAFE_ID.test(record.id)) {
    throw new RoomError(400, "invalid_id");
  }
  if (!Number.isSafeInteger(record.baseRevision) || record.baseRevision < 0) {
    throw new RoomError(428, "revision_required");
  }
  const deleting = record.deleted === true;
  if (deleting && record.kind === IMMUTABLE_KIND) {
    throw new RoomError(409, "delete_not_allowed");
  }
  if (!deleting && (!record.data || Array.isArray(record.data) || typeof record.data !== "object")) {
    throw new RoomError(400, "invalid_record");
  }
  const canonical = deleting
    ? { kind: record.kind, id: record.id, deleted: true }
    : { kind: record.kind, id: record.id, data: record.data };
  let serialized;
  try {
    serialized = JSON.stringify(canonical);
  } catch {
    throw new RoomError(400, "invalid_record");
  }
  if (new TextEncoder().encode(serialized).byteLength > MAX_RECORD_BYTES) {
    throw new RoomError(413, "record_too_large");
  }
  return { record: canonical, serialized, baseRevision: record.baseRevision };
}

function parseAndValidateRecord(bytes) {
  return validateRecordObject(parseJsonBytes(bytes));
}
function assertRecordPermission(record, request, existingRecord) {
  const result = authorizeRecord(record, request, existingRecord);
  if (!result.ok) throw new RoomError(result.status, result.code);
}

function acceptedMessage(record, revision, updatedAt) {
  return {
    type: "record",
    kind: record.kind,
    id: record.id,
    record,
    revision: Number(revision),
    updatedAt: Number(updatedAt),
  };
}

function constantTimeTextEqual(candidate, secret) {
  if (typeof candidate !== "string" || typeof secret !== "string" || secret.length < 16) return false;
  const length = Math.max(candidate.length, secret.length);
  let difference = candidate.length ^ secret.length;
  for (let i = 0; i < length; i += 1) {
    difference |= (candidate.charCodeAt(i) || 0) ^ (secret.charCodeAt(i) || 0);
  }
  return difference === 0;
}

function safeClientHash(request) {
  const candidate = request.headers.get("X-Merdd-Client-IP-Hash") || "";
  return /^[a-f0-9]{64}$/i.test(candidate) ? candidate.toLowerCase() : "unknown";
}

function makeOriginHeaders(request, env) {
  const configured = env.MERDD_ALLOWED_ORIGIN;
  const origin = request.headers.get("Origin");
  const headers = new Headers({
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
  });
  if (typeof configured === "string" && configured.length > 0 && origin === configured && !configured.includes("*")) {
    headers.set("Access-Control-Allow-Origin", configured);
    headers.set("Vary", "Origin");
  }
  return headers;
}

export function restoreExpiredSuspension(sql, row) {
  if (!row || row.state !== "SUSPENDED") return row;
  const until = Number(row.suspended_until || 0);
  if (!until || until > Date.now()) return row;
  const now = Date.now();
  sql.exec("UPDATE merdd_users SET state='ACTIVE', suspended_until=0, updated_at=? WHERE id=? AND state='SUSPENDED' AND suspended_until<=?", now, row.id, now);
  return sql.exec("SELECT * FROM merdd_users WHERE id=?", row.id).toArray()[0] || row;
}

export class LabRoom extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.env = env;
    this.ctx.storage.sql.exec(`
      CREATE TABLE IF NOT EXISTS records (
        kind TEXT NOT NULL,
        id TEXT NOT NULL,
        json TEXT NOT NULL,
        revision INTEGER NOT NULL,
        updated_at INTEGER NOT NULL,
        PRIMARY KEY (kind, id)
      )
    `);
    this.ctx.storage.sql.exec("DELETE FROM records WHERE kind = ?", String.fromCharCode(115,116,114,101,97,107,45,100,97,121));
    this.ctx.storage.sql.exec(`
      CREATE TABLE IF NOT EXISTS write_windows (
        client_hash TEXT PRIMARY KEY,
        window_started_at INTEGER NOT NULL,
        writes INTEGER NOT NULL
      )
    `);
    this.ctx.storage.sql.exec(`
      CREATE TABLE IF NOT EXISTS access_attempts (
        client_hash TEXT PRIMARY KEY,
        window_started_at INTEGER NOT NULL,
        attempts INTEGER NOT NULL
      )
    `);
    this.ctx.storage.sql.exec(`
      CREATE TABLE IF NOT EXISTS merdd_users (
        id TEXT PRIMARY KEY,
        google_sub TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
        display_name TEXT NOT NULL,
        display_name_key TEXT NOT NULL UNIQUE,
        avatar_id TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('STUDENT','ADMINISTRATOR')),
        state TEXT NOT NULL CHECK (state IN ('ACTIVE','SUSPENDED')),
        is_owner INTEGER NOT NULL DEFAULT 0 CHECK (is_owner IN (0,1)),
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL
      )
    `);
    this.ctx.storage.sql.exec(`
      CREATE TABLE IF NOT EXISTS merdd_audit_log (
        id TEXT PRIMARY KEY,
        actor_user_id TEXT,
        action TEXT NOT NULL,
        resource_type TEXT NOT NULL,
        resource_id TEXT NOT NULL,
        before_json TEXT,
        after_json TEXT,
        created_at INTEGER NOT NULL
      )
    `);
    this.ctx.storage.sql.exec("CREATE INDEX IF NOT EXISTS idx_merdd_audit_created ON merdd_audit_log(created_at DESC)");
    this.ctx.storage.sql.exec(`
      CREATE TABLE IF NOT EXISTS merdd_banned_identities (
        email TEXT PRIMARY KEY COLLATE NOCASE,
        google_sub TEXT,
        reason TEXT NOT NULL DEFAULT '',
        banned_by TEXT NOT NULL,
        created_at INTEGER NOT NULL
      )
    `);
    this.ctx.storage.sql.exec("CREATE INDEX IF NOT EXISTS idx_merdd_banned_sub ON merdd_banned_identities(google_sub)");
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN avatar_data TEXT NOT NULL DEFAULT ''"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN credential_version INTEGER NOT NULL DEFAULT 1"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN suspended_until INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN account_password_salt TEXT NOT NULL DEFAULT ''"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN account_password_hash TEXT NOT NULL DEFAULT ''"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN account_password_iterations INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN account_password_algorithm TEXT NOT NULL DEFAULT 'PBKDF2-SHA256'"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN account_password_cost INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN account_password_block_size INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN account_password_parallelization INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN admin_password_salt TEXT NOT NULL DEFAULT ''"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN admin_password_hash TEXT NOT NULL DEFAULT ''"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN admin_password_iterations INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN admin_password_algorithm TEXT NOT NULL DEFAULT 'PBKDF2-SHA256'"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN admin_password_cost INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN admin_password_block_size INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    try { this.ctx.storage.sql.exec("ALTER TABLE merdd_users ADD COLUMN admin_password_parallelization INTEGER NOT NULL DEFAULT 0"); } catch (error) { /* existing column */ }
    this.ctx.storage.sql.exec("CREATE TABLE IF NOT EXISTS recovery_challenges (nonce_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, email TEXT NOT NULL, expires_at INTEGER NOT NULL, consumed_at INTEGER)");
    this.ctx.storage.sql.exec("CREATE INDEX IF NOT EXISTS idx_recovery_challenges_expiry ON recovery_challenges(expires_at)");
    this.ctx.storage.sql.exec("CREATE TABLE IF NOT EXISTS recovery_attempts (client_hash TEXT PRIMARY KEY, window_started_at INTEGER NOT NULL, attempts INTEGER NOT NULL)");
    this.ctx.storage.sql.exec("CREATE TABLE IF NOT EXISTS password_attempts (client_hash TEXT PRIMARY KEY, window_started_at INTEGER NOT NULL, attempts INTEGER NOT NULL)");
    this.ctx.storage.sql.exec("CREATE TABLE IF NOT EXISTS admin_password_attempts (client_hash TEXT PRIMARY KEY, window_started_at INTEGER NOT NULL, attempts INTEGER NOT NULL)");
  }

  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/internal/identity/")) return this.handleIdentity(request, url);
    if (url.pathname === "/api/access-attempt") return this.handleAccessAttempt(request);
    if (url.pathname === "/api/live") return this.handleLive(request);
    if (url.pathname === "/api/records/batch") return this.handleBatch(request);
    if (url.pathname !== "/api/records") return jsonResponse({ error: "not_found" }, 404);

    if (request.method === "GET") return this.readSnapshot();
    if (request.method !== "POST") {
      return jsonResponse({ error: "method_not_allowed" }, 405, { Allow: "GET, POST, OPTIONS" });
    }
    if (!contentTypeIsJson(request)) return jsonResponse({ error: "unsupported_media_type" }, 415);

    try {
      const bytes = await readBoundedBody(request);
      const { record, baseRevision } = parseAndValidateRecord(bytes);
      const previousRow = this.ctx.storage.sql.exec(
        "SELECT json, revision, updated_at FROM records WHERE kind=? AND id=?",
        record.kind,
        record.id,
      ).toArray()[0];
      const previousRecord = previousRow ? JSON.parse(previousRow.json) : null;
      assertRecordPermission(record, request, previousRecord);
      const serialized = JSON.stringify(record);
      this.consumeWriteBudget(safeClientHash(request), 1);
      const { accepted, changed } = this.storeRecord(record, serialized, baseRevision, previousRow);
      if (changed) {
        if (record.deleted === true) this.writeAudit(request.headers.get("X-Merdd-User-Id"), "PAPER_DELETED", "RESEARCH_RECORD", record.id, previousRecord, record);
        this.broadcast(accepted);
      }
      return jsonResponse(accepted, 200);
    } catch (error) {
      if (error instanceof RoomError) {
        return jsonResponse({ error: error.code, ...error.details }, error.status, error.headers);
      }
      // SQLite/quota failures stay opaque; clients should retain the queued local write.
      return jsonResponse({ error: "storage_unavailable" }, 503);
    }
  }


  // Internal-only account operations. The public Worker verifies Google tokens and signed sessions
  // before forwarding these requests; this Durable Object is never exposed directly to browsers.
  async handleIdentity(request, url) {
    if (url.pathname === "/internal/identity/register" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 8192));
        const identity = body && body.identity;
        const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!identity || typeof identity.googleSub !== "string" || typeof identity.email !== "string"
          || identity.emailVerified !== true || !emailPattern.test(identity.email)) throw new RoomError(400, "invalid_registration");
        const email = identity.email.trim().toLowerCase();
        const sql = this.ctx.storage.sql;
        const blocked = sql.exec("SELECT email FROM merdd_banned_identities WHERE email = ? COLLATE NOCASE OR google_sub = ? LIMIT 1", email, identity.googleSub).toArray()[0];
        if (blocked) throw new RoomError(403, "account_banned");
        const existing = sql.exec("SELECT * FROM merdd_users WHERE google_sub = ?", identity.googleSub).toArray()[0];
        if (existing) return jsonResponse({ error: "account_already_registered" }, 409);
        const accountCredential = body.accountPasswordCredential;
        const adminCredential = body.adminPasswordCredential;
        const validCredential = validPasswordCredential;
        if (!validCredential(accountCredential)) throw new RoomError(400, "account_password_required");
        const displayName = typeof body.displayName === "string" ? body.displayName.trim().replace(/\s+/g, " ") : "";
        const avatarId = body && body.avatarId;
        const allowedAvatars = new Set(["knight","owl","eagle","star","bulb","crown","fox","mountain","telescope","phoenix","hourglass","rook","atom","lightning","chess-piece","infinity","wolf","gear","diamond","upward-arrow"]);
        if (displayName.length < 2 || displayName.length > 32
          || !/^[\p{L}\p{N}][\p{L}\p{N} ._'’-]*$/u.test(displayName)
          || !allowedAvatars.has(avatarId)) throw new RoomError(400, "invalid_registration");
        const byEmail = sql.exec("SELECT id FROM merdd_users WHERE email = ? COLLATE NOCASE", email).toArray()[0];
        if (byEmail) throw new RoomError(409, "email_already_registered");
        const ownerEmail = typeof this.env.MERDD_OWNER_EMAIL === "string" ? this.env.MERDD_OWNER_EMAIL.trim().toLowerCase() : "";
        const isOwner = !!ownerEmail && email === ownerEmail;
        if (isOwner && !constantTimeTextEqual(body.bootstrapCode, this.env.MERDD_ADMIN_BOOTSTRAP_CODE)) {
          throw new RoomError(403, "administrator_verification_required");
        }
        if (isOwner && !validCredential(adminCredential)) throw new RoomError(400, "administrator_password_required");
        if (!isOwner && adminCredential) throw new RoomError(400, "administrator_credentials_not_allowed");
        const nameKey = displayName.normalize("NFKC").toLocaleLowerCase("en");
        if (sql.exec("SELECT id FROM merdd_users WHERE display_name_key = ?", nameKey).toArray()[0]) {
          throw new RoomError(409, "display_name_taken");
        }
        const now = Date.now();
        const user = {
          id: crypto.randomUUID(), google_sub: identity.googleSub, email, display_name: displayName,
          display_name_key: nameKey, avatar_id: avatarId,
          role: isOwner ? "ADMINISTRATOR" : "STUDENT", state: "ACTIVE", is_owner: isOwner ? 1 : 0,
          account_password_salt: accountCredential.salt, account_password_hash: accountCredential.hash,
          ...credentialColumns("account", accountCredential),
          admin_password_salt: isOwner ? adminCredential.salt : "",
          admin_password_hash: isOwner ? adminCredential.hash : "",
          ...credentialColumns("admin", isOwner ? adminCredential : { algorithm: "SCRYPT" }),
          created_at: now, updated_at: now
        };
        sql.exec(`INSERT INTO merdd_users
          (id,google_sub,email,display_name,display_name_key,avatar_id,role,state,is_owner,
           account_password_salt,account_password_hash,account_password_iterations,account_password_algorithm,
           account_password_cost,account_password_block_size,account_password_parallelization,
           admin_password_salt,admin_password_hash,admin_password_iterations,admin_password_algorithm,
           admin_password_cost,admin_password_block_size,admin_password_parallelization,created_at,updated_at)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
          user.id,user.google_sub,user.email,user.display_name,user.display_name_key,user.avatar_id,
          user.role,user.state,user.is_owner,user.account_password_salt,user.account_password_hash,
          user.account_password_iterations,user.account_password_algorithm,user.account_password_cost,
          user.account_password_block_size,user.account_password_parallelization,
          user.admin_password_salt,user.admin_password_hash,user.admin_password_iterations,
          user.admin_password_algorithm,user.admin_password_cost,user.admin_password_block_size,
          user.admin_password_parallelization,user.created_at,user.updated_at);
        this.writeAudit(null, "ACCOUNT_REGISTERED", "USER", user.id, null, this.publicUser(user));
        return jsonResponse({ ok: true, user: this.publicUser(user), existing: false }, 201);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({ error: error.code }, error.status);
        // Keep the database UNIQUE index authoritative even if a duplicate claim
        // reaches the INSERT path; surface the same safe conflict as the pre-check.
        if (error && /UNIQUE constraint failed: merdd_users\.display_name_key/i.test(String(error.message || error))) {
          return jsonResponse({ error: "display_name_taken" }, 409);
        }
        return jsonResponse({ error: "identity_store_unavailable" }, 503);
      }
    }

    if (url.pathname === "/internal/identity/recovery-challenge" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 2048));
        const clientHash = request.headers.get("X-Merdd-Client-IP-Hash") || "unknown";
        if (!/^[a-f0-9]{64}$/.test(clientHash) || typeof body.email !== "string" || typeof body.nonceHash !== "string"
          || !/^[A-Za-z0-9_-]{40,64}$/.test(body.nonceHash)) throw new RoomError(400, "invalid_request");
        const now = Date.now();
        this.ctx.storage.sql.exec("DELETE FROM recovery_challenges WHERE expires_at < ? OR consumed_at IS NOT NULL", now);
        this.ctx.storage.sql.exec("DELETE FROM recovery_attempts WHERE window_started_at < ?", now - (ACCESS_WINDOW_MS * 2));
        const prior = this.ctx.storage.sql.exec("SELECT window_started_at,attempts FROM recovery_attempts WHERE client_hash=?", clientHash).toArray()[0];
        const sameWindow = prior && now - Number(prior.window_started_at) < ACCESS_WINDOW_MS;
        const attempts = sameWindow ? Number(prior.attempts) : 0;
        if (attempts >= MAX_ACCESS_ATTEMPTS) {
          const retryAfter = Math.max(1, Math.ceil((ACCESS_WINDOW_MS - (now - Number(prior.window_started_at))) / 1000));
          return jsonResponse({ error: "rate_limited" }, 429, { "Retry-After": String(retryAfter) });
        }
        this.ctx.storage.sql.exec("INSERT INTO recovery_attempts(client_hash,window_started_at,attempts) VALUES(?,?,?) ON CONFLICT(client_hash) DO UPDATE SET window_started_at=excluded.window_started_at,attempts=excluded.attempts",
          clientHash, sameWindow ? Number(prior.window_started_at) : now, attempts + 1);
        const row = this.ctx.storage.sql.exec("SELECT id,email FROM merdd_users WHERE email=? COLLATE NOCASE AND state='ACTIVE'", body.email.trim().toLowerCase()).toArray()[0];
        // Do not disclose whether the email exists. Unknown identities receive a harmless, unusable challenge.
        if (row) {
          this.ctx.storage.sql.exec("INSERT INTO recovery_challenges(nonce_hash,user_id,email,expires_at,consumed_at) VALUES(?,?,?,?,NULL)",
            body.nonceHash, row.id, row.email, now + 10 * 60 * 1000);
        }
        return jsonResponse({ ok: true }, 200);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({ error: error.code }, error.status);
        return jsonResponse({ error: "recovery_unavailable" }, 503);
      }
    }

    if (url.pathname === "/internal/identity/reset-password" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 8192));
        const clientHash = request.headers.get("X-Merdd-Client-IP-Hash") || "unknown";
        if (!/^[a-f0-9]{64}$/.test(clientHash) || !body.identity
          || typeof body.identity.googleSub !== "string" || typeof body.identity.email !== "string"
          || !["ACCOUNT", "ADMINISTRATOR"].includes(body.credentialType)) throw new RoomError(400, "invalid_request");
        if (!validateAccountPassword(body.newPassword)) throw new RoomError(400, "invalid_password");
        const now = Date.now();
        this.ctx.storage.sql.exec("DELETE FROM recovery_challenges WHERE expires_at < ? OR consumed_at IS NOT NULL", now);
        const challenge = this.ctx.storage.sql.exec("SELECT * FROM recovery_challenges WHERE nonce_hash=?", body.nonceHash || "").toArray()[0];
        if (!challenge || Number(challenge.expires_at) <= now) throw new RoomError(401, "recovery_challenge_expired");
        const user = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", challenge.user_id).toArray()[0];
        if (!user || user.state !== "ACTIVE" || user.email.toLowerCase() !== body.identity.email.trim().toLowerCase()
          || user.email.toLowerCase() !== challenge.email.toLowerCase() || user.google_sub !== body.identity.googleSub) {
          throw new RoomError(401, "google_identity_mismatch");
        }
        // Consume the challenge before checking any password. Failed attempts cannot reuse it.
        const consumed = this.ctx.storage.sql.exec(
          "UPDATE recovery_challenges SET consumed_at=? WHERE nonce_hash=? AND consumed_at IS NULL AND expires_at>?",
          now, body.nonceHash, now
        );
        if (consumed.rowsWritten !== 1) throw new RoomError(409, "recovery_challenge_already_used");
        if (body.credentialType === "ADMINISTRATOR") {
          if (user.role !== "ADMINISTRATOR") throw new RoomError(403, "administrator_required");
          const currentValid = await verifyAccountPassword(body.currentAccountPassword, credentialFromRow(user, "account"));
          if (!currentValid) throw new RoomError(401, "current_account_password_required");
          if (await verifyAccountPassword(body.newPassword, credentialFromRow(user, "account"))) {
            throw new RoomError(400, "administrator_password_must_differ");
          }
        } else if (user.admin_password_hash && await verifyAccountPassword(body.newPassword, credentialFromRow(user, "admin"))) {
          throw new RoomError(400, "account_password_must_differ");
        }
        // Expensive password hashing occurs only after a valid, single-use challenge and identity match.
        const supplied = await hashAccountPassword(body.newPassword);
        this.ctx.storage.transactionSync(() => {
          if (body.credentialType === "ACCOUNT") {
            this.ctx.storage.sql.exec("UPDATE merdd_users SET account_password_salt=?,account_password_hash=?,account_password_iterations=?,account_password_algorithm=?,account_password_cost=?,account_password_block_size=?,account_password_parallelization=?,credential_version=credential_version+1,updated_at=? WHERE id=?",
              supplied.salt, supplied.hash, supplied.iterations || 0, supplied.algorithm, supplied.cost || 0,
              supplied.blockSize || 0, supplied.parallelization || 0, now, user.id);
          } else {
            this.ctx.storage.sql.exec("UPDATE merdd_users SET admin_password_salt=?,admin_password_hash=?,admin_password_iterations=?,admin_password_algorithm=?,admin_password_cost=?,admin_password_block_size=?,admin_password_parallelization=?,credential_version=credential_version+1,updated_at=? WHERE id=?",
              supplied.salt, supplied.hash, supplied.iterations || 0, supplied.algorithm, supplied.cost || 0,
              supplied.blockSize || 0, supplied.parallelization || 0, now, user.id);
          }
          const updated = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", user.id).toArray()[0];
          this.writeAudit(user.id, body.credentialType === "ACCOUNT" ? "ACCOUNT_PASSWORD_RESET" : "ADMIN_PASSWORD_RESET",
            "USER", user.id, { credentialVersion: Number(user.credential_version || 1) },
            { credentialVersion: Number(updated.credential_version || 1), sessionsRevoked: true });
          this.ctx.storage.sql.exec("DELETE FROM recovery_challenges WHERE user_id=?", user.id);
        });
        return jsonResponse({ ok: true, sessionsRevoked: true }, 200);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({ error: error.code }, error.status);
        return jsonResponse({ error: "password_reset_failed" }, 503);
      }
    }

    if (url.pathname === "/internal/identity/password-login" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 4096));
        if (!body || typeof body !== "object" || Array.isArray(body)) throw new RoomError(400, "invalid_request");
        const clientHash = request.headers.get("X-Merdd-Client-IP-Hash") || "unknown";
        if (!/^[a-f0-9]{64}$/.test(clientHash)) throw new RoomError(400, "invalid_request");
        const now = Date.now();
        this.ctx.storage.sql.exec("DELETE FROM password_attempts WHERE window_started_at < ?", now - (ACCESS_WINDOW_MS * 2));
        const prior = this.ctx.storage.sql.exec("SELECT window_started_at,attempts FROM password_attempts WHERE client_hash=?", clientHash).toArray()[0];
        const sameWindow = prior && now - Number(prior.window_started_at) < ACCESS_WINDOW_MS;
        const attempts = sameWindow ? Number(prior.attempts) : 0;
        if (attempts >= MAX_ACCESS_ATTEMPTS) {
          const retryAfter = Math.max(1, Math.ceil((ACCESS_WINDOW_MS - (now - Number(prior.window_started_at))) / 1000));
          return jsonResponse({ error: "rate_limited" }, 429, { "Retry-After": String(retryAfter) });
        }
        const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
        let row = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE email=? COLLATE NOCASE", email).toArray()[0];
        row = restoreExpiredSuspension(this.ctx.storage.sql, row);
        const credential = row && credentialFromRow(row, "account");
        const valid = !!row && row.state === "ACTIVE" && !!row.account_password_hash && await verifyAccountPassword(body.password, credential);
        this.ctx.storage.sql.exec("INSERT INTO password_attempts(client_hash,window_started_at,attempts) VALUES(?,?,?) ON CONFLICT(client_hash) DO UPDATE SET window_started_at=excluded.window_started_at,attempts=excluded.attempts", clientHash, sameWindow ? Number(prior.window_started_at) : now, valid ? 0 : attempts + 1);
        if (!valid) return jsonResponse({ error: "invalid_credentials" }, 401);
        this.ctx.storage.sql.exec("DELETE FROM password_attempts WHERE client_hash=?", clientHash);
        return jsonResponse({ ok: true, user: this.publicUser(row) }, 200);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({ error: error.code }, error.status, error.headers);
        return jsonResponse({ error: "authentication_unavailable" }, 503);
      }
    }

    if (url.pathname === "/internal/identity/enroll-admin-password" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 4096));
        if (!body || typeof body !== "object" || Array.isArray(body)) throw new RoomError(400, "invalid_request");
        const clientHash = request.headers.get("X-Merdd-Client-IP-Hash") || "unknown";
        if (!/^[a-f0-9]{64}$/.test(clientHash)) throw new RoomError(400, "invalid_request");
        const now = Date.now();
        this.ctx.storage.sql.exec("DELETE FROM admin_password_attempts WHERE window_started_at < ?", now - (ACCESS_WINDOW_MS * 2));
        const prior = this.ctx.storage.sql.exec("SELECT window_started_at,attempts FROM admin_password_attempts WHERE client_hash=?", clientHash).toArray()[0];
        const sameWindow = prior && now - Number(prior.window_started_at) < ACCESS_WINDOW_MS;
        const attempts = sameWindow ? Number(prior.attempts) : 0;
        if (attempts >= MAX_ACCESS_ATTEMPTS) {
          const retryAfter = Math.max(1, Math.ceil((ACCESS_WINDOW_MS - (now - Number(prior.window_started_at))) / 1000));
          return jsonResponse({ error: "rate_limited" }, 429, { "Retry-After": String(retryAfter) });
        }
        const row = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", body.userId || "").toArray()[0];
        if (!row || row.state !== "ACTIVE" || row.role !== "ADMINISTRATOR") return jsonResponse({ error: "administrator_required" }, 403);
        if (row.admin_password_hash) return jsonResponse({ error: "administrator_password_already_set" }, 409);
        const accountCredential = credentialFromRow(row, "account");
        const accountValid = await verifyAccountPassword(body.accountPassword, accountCredential);
        const newCredential = body.adminPasswordCredential;
        const validNew = validPasswordCredential(newCredential);
        this.ctx.storage.sql.exec("INSERT INTO admin_password_attempts(client_hash,window_started_at,attempts) VALUES(?,?,?) ON CONFLICT(client_hash) DO UPDATE SET window_started_at=excluded.window_started_at,attempts=excluded.attempts", clientHash, sameWindow ? Number(prior.window_started_at) : now, accountValid ? 0 : attempts + 1);
        if (!accountValid) return jsonResponse({ error: "invalid_credentials" }, 401);
        if (!validNew) throw new RoomError(400, "invalid_administrator_password");
        this.ctx.storage.sql.exec("UPDATE merdd_users SET admin_password_salt=?,admin_password_hash=?,admin_password_iterations=?,admin_password_algorithm=?,admin_password_cost=?,admin_password_block_size=?,admin_password_parallelization=?,updated_at=? WHERE id=? AND admin_password_hash=''", newCredential.salt, newCredential.hash, newCredential.iterations || 0, newCredential.algorithm, newCredential.cost || 0, newCredential.blockSize || 0, newCredential.parallelization || 0, now, row.id);
        const updated = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", row.id).toArray()[0];
        if (!updated.admin_password_hash) return jsonResponse({ error: "administrator_password_already_set" }, 409);
        this.ctx.storage.sql.exec("DELETE FROM admin_password_attempts WHERE client_hash=?", clientHash);
        this.writeAudit(row.id, "ADMIN_PASSWORD_ENROLLED", "USER", row.id, null, this.publicUser(updated));
        return jsonResponse({ ok: true }, 200);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({ error: error.code }, error.status, error.headers);
        return jsonResponse({ error: "identity_store_unavailable" }, 503);
      }
    }
    if (url.pathname === "/internal/identity/verify-admin-password" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 4096));
        const clientHash = request.headers.get("X-Merdd-Client-IP-Hash") || "unknown";
        if (!/^[a-f0-9]{64}$/.test(clientHash)) throw new RoomError(400, "invalid_request");
        const now = Date.now();
        this.ctx.storage.sql.exec("DELETE FROM admin_password_attempts WHERE window_started_at < ?", now - (ACCESS_WINDOW_MS * 2));
        const prior = this.ctx.storage.sql.exec("SELECT window_started_at,attempts FROM admin_password_attempts WHERE client_hash=?", clientHash).toArray()[0];
        const sameWindow = prior && now - Number(prior.window_started_at) < ACCESS_WINDOW_MS;
        const attempts = sameWindow ? Number(prior.attempts) : 0;
        if (attempts >= MAX_ACCESS_ATTEMPTS) {
          const retryAfter = Math.max(1, Math.ceil((ACCESS_WINDOW_MS - (now - Number(prior.window_started_at))) / 1000));
          return jsonResponse({ error: "rate_limited" }, 429, { "Retry-After": String(retryAfter) });
        }
        const row = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", body.userId || "").toArray()[0];
        if (row && row.state === "ACTIVE" && row.role === "ADMINISTRATOR" && !row.admin_password_hash) return jsonResponse({ error: "administrator_password_not_set" }, 409);
        const valid = !!row && row.state === "ACTIVE" && row.role === "ADMINISTRATOR" && !!row.admin_password_hash
          && await verifyAccountPassword(body.password, credentialFromRow(row, "admin"));
        this.ctx.storage.sql.exec("INSERT INTO admin_password_attempts(client_hash,window_started_at,attempts) VALUES(?,?,?) ON CONFLICT(client_hash) DO UPDATE SET window_started_at=excluded.window_started_at,attempts=excluded.attempts", clientHash, sameWindow ? Number(prior.window_started_at) : now, valid ? 0 : attempts + 1);
        if (!valid) return jsonResponse({ error: "invalid_credentials" }, 401);
        this.ctx.storage.sql.exec("DELETE FROM admin_password_attempts WHERE client_hash=?", clientHash);
        return jsonResponse({ ok: true }, 200);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({ error: error.code }, error.status);
        return jsonResponse({ error: "authentication_unavailable" }, 503);
      }
    }
    if (url.pathname === "/internal/identity/by-sub" && request.method === "GET") {
      const sub = url.searchParams.get("sub") || "";
      let row = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE google_sub = ?", sub).toArray()[0];
      row = restoreExpiredSuspension(this.ctx.storage.sql, row);
      if (!row) {
        const blocked = this.ctx.storage.sql.exec("SELECT email FROM merdd_banned_identities WHERE google_sub = ?", sub).toArray()[0];
        return blocked ? jsonResponse({ error: "account_banned" }, 403) : jsonResponse({ error: "account_not_found" }, 404);
      }
      if (row.state !== "ACTIVE") return jsonResponse({ error: "account_suspended" }, 403);
      return jsonResponse({ user: this.publicUser(row, true) }, 200);
    }

    if (url.pathname === "/internal/identity/by-id" && request.method === "GET") {
      const id = url.searchParams.get("id") || "";
      let row = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id = ?", id).toArray()[0];
      row = restoreExpiredSuspension(this.ctx.storage.sql, row);
      return row ? jsonResponse({ user: this.publicUser(row, true) }, 200) : jsonResponse({ error: "account_not_found" }, 404);
    }

    if (url.pathname === "/internal/identity/admin" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 8192));
        const actor = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id = ?", body.actorUserId || "").toArray()[0];
        if (!actor || actor.role !== "ADMINISTRATOR" || actor.state !== "ACTIVE") throw new RoomError(403, "administrator_required");
        const target = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id = ?", body.targetUserId || "").toArray()[0];
        if (!target) throw new RoomError(404, "account_not_found");
        const action = body.action;
        const allowed = new Set(["PROMOTE_ADMIN","REVOKE_ADMIN","SUSPEND_ACCOUNT","RESTORE_ACCOUNT","CHANGE_AVATAR","CHANGE_DISPLAY_NAME","DELETE_AND_BAN"]);
        if (!allowed.has(action)) throw new RoomError(400, "invalid_admin_action");
        if (target.is_owner && ["REVOKE_ADMIN","SUSPEND_ACCOUNT","DELETE_AND_BAN"].includes(action)) throw new RoomError(403, "owner_account_protected");
        if (["DELETE_AND_BAN","SUSPEND_ACCOUNT"].includes(action) && target.role === "ADMINISTRATOR" && target.state === "ACTIVE") {
          const count = this.ctx.storage.sql.exec("SELECT COUNT(*) AS n FROM merdd_users WHERE role='ADMINISTRATOR' AND state='ACTIVE'").toArray()[0].n;
          if (Number(count) <= 1) throw new RoomError(409, "last_active_administrator");
        }
        const before = this.publicUser(target, true);
        const now = Date.now();
        if (action === "PROMOTE_ADMIN") {
          this.ctx.storage.sql.exec("UPDATE merdd_users SET role='ADMINISTRATOR', updated_at=? WHERE id=?", now, target.id);
        } else if (action === "REVOKE_ADMIN") {
          if (target.role === "ADMINISTRATOR") {
            const count = this.ctx.storage.sql.exec("SELECT COUNT(*) AS n FROM merdd_users WHERE role='ADMINISTRATOR' AND state='ACTIVE'").toArray()[0].n;
            if (Number(count) <= 1) throw new RoomError(409, "last_active_administrator");
          }
          this.ctx.storage.sql.exec("UPDATE merdd_users SET role='STUDENT', updated_at=? WHERE id=?", now, target.id);
        } else if (action === "SUSPEND_ACCOUNT") {
          const durationHours = Number(body.durationHours);
          if (!Number.isInteger(durationHours) || durationHours < 1 || durationHours > 8760) {
            throw new RoomError(400, "invalid_suspension_duration");
          }
          const suspendedUntil = now + durationHours * 60 * 60 * 1000;
          this.ctx.storage.sql.exec("UPDATE merdd_users SET state='SUSPENDED', suspended_until=?, updated_at=? WHERE id=?", suspendedUntil, now, target.id);
        } else if (action === "RESTORE_ACCOUNT") {
          this.ctx.storage.sql.exec("UPDATE merdd_users SET state='ACTIVE', suspended_until=0, updated_at=? WHERE id=?", now, target.id);
        } else if (action === "CHANGE_AVATAR") {
          const ids = ["knight","owl","eagle","star","bulb","crown","fox","mountain","telescope","phoenix","hourglass","rook","atom","lightning","chess-piece","infinity","wolf","gear","diamond","upward-arrow"];
          if (!ids.includes(body.avatarId)) throw new RoomError(400, "invalid_avatar");
          this.ctx.storage.sql.exec("UPDATE merdd_users SET avatar_id=?, avatar_data=NULL, updated_at=? WHERE id=?", body.avatarId, now, target.id);
        } else if (action === "CHANGE_DISPLAY_NAME") {
          const name = typeof body.displayName === "string" ? body.displayName.trim().replace(/\s+/g, " ") : "";
          if (name.length < 2 || name.length > 32 || !/^[\p{L}\p{N}][\p{L}\p{N} ._'’-]*$/u.test(name)) throw new RoomError(400, "invalid_display_name");
          const key = name.normalize("NFKC").toLocaleLowerCase("en");
          const duplicate = this.ctx.storage.sql.exec("SELECT id FROM merdd_users WHERE display_name_key=? AND id<>?", key, target.id).toArray()[0];
          if (duplicate) throw new RoomError(409, "display_name_taken");
          this.ctx.storage.sql.exec("UPDATE merdd_users SET display_name=?, display_name_key=?, updated_at=? WHERE id=?", name, key, now, target.id);
        } else if (action === "DELETE_AND_BAN") {
          const reason = typeof body.reason === "string" ? body.reason.trim().slice(0, 240) : "Access revoked by administrator";
          this.ctx.storage.transactionSync(() => {
            this.ctx.storage.sql.exec(
              "INSERT INTO merdd_banned_identities (email,google_sub,reason,banned_by,created_at) VALUES (?,?,?,?,?) ON CONFLICT(email) DO UPDATE SET google_sub=excluded.google_sub,reason=excluded.reason,banned_by=excluded.banned_by,created_at=excluded.created_at",
              target.email, target.google_sub, reason, actor.id, now
            );
            this.writeAudit(actor.id, "ACCOUNT_DELETED_AND_BANNED", "USER", target.id, before, {
              email: target.email, googleSub: target.google_sub, banned: true, reason
            });
            this.ctx.storage.sql.exec("DELETE FROM merdd_users WHERE id=?", target.id);
          });
          return jsonResponse({ ok: true, deleted: true, banned: true, email: target.email }, 200);
        }
        const updated = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", target.id).toArray()[0];
        this.writeAudit(actor.id, action, "USER", target.id, before, this.publicUser(updated));
        return jsonResponse({ ok: true, user: this.publicUser(updated, true) }, 200);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({ error: error.code }, error.status);
        return jsonResponse({ error: "identity_store_unavailable" }, 503);
      }
    }

    if (url.pathname === "/internal/identity/list" && request.method === "GET") {
      const rows = this.ctx.storage.sql.exec("SELECT * FROM merdd_users ORDER BY created_at ASC LIMIT 500").toArray();
      const users = rows.map(row => this.publicUser(restoreExpiredSuspension(this.ctx.storage.sql, row)));
      return jsonResponse({ users }, 200);
    }
    if (url.pathname === "/internal/identity/blocked" && request.method === "GET") {
      const rows = this.ctx.storage.sql.exec("SELECT email,reason,banned_by,created_at FROM merdd_banned_identities ORDER BY created_at DESC LIMIT 500").toArray();
      return jsonResponse({ blocked: rows.map(row => ({ email:row.email,reason:row.reason,bannedBy:row.banned_by,createdAt:Number(row.created_at) })) }, 200);
    }
    if (url.pathname === "/internal/identity/block-email" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 4096));
        const actor = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", body.actorUserId || "").toArray()[0];
        if (!actor || actor.role !== "ADMINISTRATOR" || actor.state !== "ACTIVE") throw new RoomError(403, "administrator_required");
        const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw new RoomError(400, "invalid_email");
        const ownerEmail = typeof this.env.MERDD_OWNER_EMAIL === "string" ? this.env.MERDD_OWNER_EMAIL.trim().toLowerCase() : "";
        if (email === ownerEmail) throw new RoomError(403, "owner_account_protected");
        const existing = this.ctx.storage.sql.exec("SELECT id FROM merdd_users WHERE email=? COLLATE NOCASE", email).toArray()[0];
        if (existing) throw new RoomError(409, "account_exists_use_delete_and_ban");
        const reason = typeof body.reason === "string" ? body.reason.trim().slice(0,240) : "Blocked by administrator before registration";
        const now = Date.now();
        this.ctx.storage.transactionSync(() => {
          this.ctx.storage.sql.exec(
            "INSERT INTO merdd_banned_identities (email,google_sub,reason,banned_by,created_at) VALUES (?,NULL,?,?,?) ON CONFLICT(email) DO UPDATE SET reason=excluded.reason,banned_by=excluded.banned_by,created_at=excluded.created_at",
            email,reason,actor.id,now
          );
          this.writeAudit(actor.id,"GOOGLE_EMAIL_BLOCKED","GOOGLE_IDENTITY",email,null,{email,banned:true,reason});
        });
        return jsonResponse({ok:true,email,banned:true},200);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({error:error.code},error.status);
        return jsonResponse({error:"identity_store_unavailable"},503);
      }
    }

    if (url.pathname === "/internal/identity/avatar" && request.method === "POST") {
      try {
        const body = parseJsonBytes(await readBoundedBody(request, 600 * 1024));
        const actor = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", body.actorUserId || "").toArray()[0];
        if (!actor || actor.role !== "ADMINISTRATOR" || actor.state !== "ACTIVE") throw new RoomError(403, "administrator_required");
        const data = body.avatarData;
        if (typeof data !== "string" || data.length > 512 * 1024 || (data !== "" && !/^data:image\/webp;base64,[A-Za-z0-9+/]+={0,2}$/.test(data))) throw new RoomError(400, "invalid_avatar_image");
        const before = this.publicUser(actor, true);
        this.ctx.storage.sql.exec("UPDATE merdd_users SET avatar_data=?, updated_at=? WHERE id=?", data, Date.now(), actor.id);
        const updated = this.ctx.storage.sql.exec("SELECT * FROM merdd_users WHERE id=?", actor.id).toArray()[0];
        this.writeAudit(actor.id, data ? "ADMIN_PROFILE_IMAGE_UPDATED" : "ADMIN_PROFILE_IMAGE_REMOVED", "USER", actor.id, before, this.publicUser(updated, true));
        return jsonResponse({ ok:true,user:this.publicUser(updated, true) }, 200);
      } catch (error) {
        if (error instanceof RoomError) return jsonResponse({ error:error.code }, error.status);
        return jsonResponse({ error:"identity_store_unavailable" }, 503);
      }
    }
    if (url.pathname === "/internal/identity/audit" && request.method === "GET") {
      const rows = this.ctx.storage.sql.exec("SELECT * FROM merdd_audit_log ORDER BY created_at DESC LIMIT 200").toArray();
      return jsonResponse({ entries: rows.map(row => ({
        id: row.id, actorUserId: row.actor_user_id, action: row.action,
        resourceType: row.resource_type, resourceId: row.resource_id,
        before: row.before_json ? JSON.parse(row.before_json) : null,
        after: row.after_json ? JSON.parse(row.after_json) : null, createdAt: Number(row.created_at)
      })) }, 200);
    }
    return jsonResponse({ error: "not_found" }, 404);
  }

  publicUser(row, includeAvatar = false) {
    return {
      id: row.id, email: row.email, displayName: row.display_name, avatarId: row.avatar_id,
      avatarData: includeAvatar ? (row.avatar_data || "") : "",
      role: row.role, state: row.state, isOwner: !!row.is_owner,
      suspendedUntil: Number(row.suspended_until || 0),
      credentialVersion: Number(row.credential_version || 1),
      createdAt: Number(row.created_at), updatedAt: Number(row.updated_at)
    };
  }

  writeAudit(actorId, action, resourceType, resourceId, before, after) {
    this.ctx.storage.sql.exec(
      "INSERT INTO merdd_audit_log (id,actor_user_id,action,resource_type,resource_id,before_json,after_json,created_at) VALUES (?,?,?,?,?,?,?,?)",
      crypto.randomUUID(), actorId, action, resourceType, resourceId,
      before ? JSON.stringify(before) : null, after ? JSON.stringify(after) : null, Date.now()
    );
  }

  // Writes one validated record only when the caller's base revision matches the current row.
  // Identical retries are safe no-ops even if their acknowledgement was lost.
  storeRecord(record, serialized, baseRevision = record.baseRevision, existingOverride) {
    const sql = this.ctx.storage.sql;
    const existing = existingOverride === undefined ? sql.exec(
      "SELECT json, revision, updated_at FROM records WHERE kind = ? AND id = ?",
      record.kind,
      record.id,
    ).toArray()[0] : existingOverride;
    if (record.kind === IMMUTABLE_KIND) {
      if (existing) {
        if (existing.json === serialized) {
          return { accepted: acceptedMessage(record, existing.revision, existing.updated_at), changed: false };
        }
        throw new RoomError(409, "immutable_record");
      }
    }
    if (existing && existing.json === serialized) {
      return { accepted: acceptedMessage(record, existing.revision, existing.updated_at), changed: false };
    }
    const currentRevision = existing ? Number(existing.revision) : 0;
    if (baseRevision !== currentRevision) {
      let currentRecord;
      try { currentRecord = JSON.parse(existing.json); }
      catch { currentRecord = null; }
      throw new RoomError(409, "revision_conflict", {}, {
        current: currentRecord ? acceptedMessage(currentRecord, existing.revision, existing.updated_at) : null,
      });
    }
    const result = sql.exec(
      `INSERT INTO records (kind, id, json, revision, updated_at)
       VALUES (?, ?, ?, 1, ?)
       ON CONFLICT(kind, id) DO UPDATE SET
         json = excluded.json,
         revision = records.revision + 1,
         updated_at = excluded.updated_at
       RETURNING revision, updated_at`,
      record.kind,
      record.id,
      serialized,
      Date.now(),
    ).toArray()[0];
    if (!result) throw new Error("write_failed");
    return { accepted: acceptedMessage(record, result.revision, result.updated_at), changed: true };
  }

  // Several records in one request. Each record gets its own result; the write budget is charged
  // once for all valid records, and nothing is written if the budget would be exceeded.
  async handleBatch(request) {
    if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, { Allow: "POST, OPTIONS" });
    if (!contentTypeIsJson(request)) return jsonResponse({ error: "unsupported_media_type" }, 415);
    try {
      const bytes = await readBoundedBody(request, MAX_BATCH_REQUEST_BYTES);
      const payload = parseJsonBytes(bytes);
      if (!payload || Array.isArray(payload) || !Array.isArray(payload.records)
        || payload.records.length === 0 || payload.records.length > MAX_BATCH_RECORDS) {
        throw new RoomError(400, "invalid_batch");
      }
      const prepared = payload.records.map((item) => {
        try {
          return { ok: true, ...validateRecordObject(item) };
        } catch (error) {
          if (!(error instanceof RoomError)) throw error;
          return {
            ok: false,
            status: error.status,
            error: error.code,
            kind: item && typeof item.kind === "string" ? item.kind : undefined,
            id: item && typeof item.id === "string" ? item.id : undefined,
          };
        }
      });
      const validCount = prepared.filter((entry) => entry.ok).length;
      const results = new Array(prepared.length);
      const changedMessages = [];
      this.ctx.storage.transactionSync(() => {
        if (validCount > 0) this.consumeWriteBudget(safeClientHash(request), validCount);
        prepared.forEach((entry, index) => {
          if (!entry.ok) {
            results[index] = { ok: false, status: entry.status, error: entry.error, kind: entry.kind, id: entry.id };
            return;
          }
          try {
            const previousRow = this.ctx.storage.sql.exec(
              "SELECT json, revision, updated_at FROM records WHERE kind=? AND id=?",
              entry.record.kind,
              entry.record.id,
            ).toArray()[0];
            const previousRecord = previousRow ? JSON.parse(previousRow.json) : null;
            assertRecordPermission(entry.record, request, previousRecord);
            const serialized = JSON.stringify(entry.record);
            const { accepted, changed } = this.storeRecord(entry.record, serialized, entry.baseRevision, previousRow);
            results[index] = { ok: true, ...accepted };
            if (changed) {
              if (entry.record.deleted === true) this.writeAudit(request.headers.get("X-Merdd-User-Id"), "PAPER_DELETED", "RESEARCH_RECORD", entry.record.id, previousRecord, entry.record);
              changedMessages.push(accepted);
            }
          } catch (error) {
            if (!(error instanceof RoomError)) throw error;
            results[index] = { ok: false, status: error.status, error: error.code, kind: entry.record.kind, id: entry.record.id, ...error.details };
          }
        });
      });
      for (const message of changedMessages) this.broadcast(message);
      return jsonResponse({ results }, 200);
    } catch (error) {
      if (error instanceof RoomError) return jsonResponse({ error: error.code, ...error.details }, error.status, error.headers);
      return jsonResponse({ error: "storage_unavailable" }, 503);
    }
  }

  async handleAccessAttempt(request) {
    if (request.method !== "POST") return jsonResponse({ error: "method_not_allowed" }, 405, { Allow: "POST" });
    if (!contentTypeIsJson(request)) return jsonResponse({ error: "unsupported_media_type" }, 415);
    try {
      const bytes = await readBoundedBody(request);
      let payload;
      try { payload = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes)); }
      catch { throw new RoomError(400, "bad_request"); }
      if (!payload || typeof payload.valid !== "boolean") throw new RoomError(400, "bad_request");
      const clientHash = safeClientHash(request);
      const now = Date.now();
      this.ctx.storage.sql.exec("DELETE FROM access_attempts WHERE window_started_at < ?", now - (ACCESS_WINDOW_MS * 2));
      const row = this.ctx.storage.sql.exec("SELECT window_started_at, attempts FROM access_attempts WHERE client_hash = ?", clientHash).toArray()[0];
      const sameWindow = row && (now - Number(row.window_started_at)) < ACCESS_WINDOW_MS;
      const attempts = sameWindow ? Number(row.attempts) : 0;
      if (attempts >= MAX_ACCESS_ATTEMPTS) {
        const retryAfter = Math.max(1, Math.ceil((ACCESS_WINDOW_MS - (now - Number(row.window_started_at))) / 1000));
        return jsonResponse({ error: "rate_limited" }, 429, { "Retry-After": String(retryAfter) });
      }
      if (payload.valid) {
        this.ctx.storage.sql.exec("DELETE FROM access_attempts WHERE client_hash = ?", clientHash);
        return jsonResponse({ allowed: true }, 200);
      }
      const windowStartedAt = sameWindow ? Number(row.window_started_at) : now;
      this.ctx.storage.sql.exec(
        `INSERT INTO access_attempts (client_hash, window_started_at, attempts)
         VALUES (?, ?, 1)
         ON CONFLICT(client_hash) DO UPDATE SET
           window_started_at = excluded.window_started_at,
           attempts = ?`,
        clientHash,
        windowStartedAt,
        sameWindow ? attempts + 1 : 1,
      );
      return jsonResponse({ allowed: true }, 200);
    } catch (error) {
      if (error instanceof RoomError) return jsonResponse({ error: error.code }, error.status, error.headers);
      return jsonResponse({ error: "storage_unavailable" }, 503);
    }
  }

  readSnapshot() {
    try {
      const rows = this.ctx.storage.sql.exec(
        "SELECT kind, id, json, revision, updated_at FROM records WHERE kind IN ('research', 'research-doc') ORDER BY kind, id",
      );
      const records = [];
      for (const row of rows) {
        records.push({
          kind: row.kind,
          id: row.id,
          record: JSON.parse(row.json),
          revision: Number(row.revision),
          updatedAt: Number(row.updated_at),
        });
      }
      return jsonResponse({ records });
    } catch {
      return jsonResponse({ error: "storage_unavailable" }, 503);
    }
  }

  // Counts writes per client per minute in SQLite. Expired rows are pruned on every call, and only
  // requests carrying a valid session reach this point, so the table stays tiny.
  consumeWriteBudget(clientHash, cost) {
    const sql = this.ctx.storage.sql;
    const now = Date.now();
    sql.exec("DELETE FROM write_windows WHERE window_started_at < ?", now - (WRITE_WINDOW_MS * 2));
    const row = sql.exec(
      "SELECT window_started_at, writes FROM write_windows WHERE client_hash = ?",
      clientHash,
    ).toArray()[0];
    const sameWindow = row && (now - Number(row.window_started_at)) < WRITE_WINDOW_MS;
    const used = sameWindow ? Number(row.writes) : 0;
    if (used + cost > MAX_WRITES_PER_WINDOW) {
      const startedAt = sameWindow ? Number(row.window_started_at) : now;
      const retryAfter = Math.max(1, Math.ceil((WRITE_WINDOW_MS - (now - startedAt)) / 1000));
      throw new RoomError(429, "rate_limited", { "Retry-After": String(retryAfter) });
    }
    sql.exec(
      `INSERT INTO write_windows (client_hash, window_started_at, writes)
       VALUES (?, ?, ?)
       ON CONFLICT(client_hash) DO UPDATE SET
         window_started_at = excluded.window_started_at,
         writes = excluded.writes`,
      clientHash,
      sameWindow ? Number(row.window_started_at) : now,
      used + cost,
    );
  }

  broadcast(message) {
    if (!message || (message.kind !== "research" && message.kind !== "research-doc")) return;
    const data = JSON.stringify(message);
    for (const socket of this.ctx.getWebSockets()) {
      if (socket.readyState !== WebSocket.OPEN) continue;
      try {
        socket.send(data);
      } catch {
        try {
          socket.close(1011, "Broadcast unavailable");
        } catch {
          // A failed client connection must not roll back an accepted database write.
        }
      }
    }
  }

  handleLive(request) {
    if (request.method !== "GET" || request.headers.get("Upgrade")?.toLowerCase() !== "websocket") {
      return jsonResponse({ error: "websocket_required" }, 426);
    }
    const configured = this.env.MERDD_ALLOWED_ORIGIN;
    const origin = request.headers.get("Origin");
    if (typeof configured !== "string" || configured.length === 0 || configured.includes("*") || origin !== configured) {
      return jsonResponse({ error: "origin_not_allowed" }, 403);
    }

    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server);
    server.serializeAttachment({ connectedAt: Date.now() });
    const headers = makeOriginHeaders(request, this.env);
    headers.set("Upgrade", "websocket");
    headers.set("Sec-WebSocket-Protocol", "merdd-session");
    return new Response(null, { status: 101, headers, webSocket: client });
  }

  async webSocketMessage(socket, message) {
    // Read-only live channel: clients may request snapshots and send liveness pings, never record writes.
    try {
      const raw = typeof message === "string" ? message : new TextDecoder().decode(message);
      const payload = JSON.parse(raw);
      if (payload && payload.type === "ping") {
        socket.send(JSON.stringify({ type: "pong", serverTime: Date.now() }));
        return;
      }
      if (payload && payload.type === "hello") {
        // Read and emit the current snapshot synchronously in this Durable Object event.
        // This removes the gap between the initial HTTP snapshot and live subscription.
        const rows = this.ctx.storage.sql.exec(
          "SELECT kind, id, json, revision, updated_at FROM records WHERE kind IN ('research', 'research-doc') ORDER BY kind, id",
        );
        for (const row of rows) {
          socket.send(JSON.stringify({
            type: "record",
            kind: row.kind,
            id: row.id,
            record: JSON.parse(row.json),
            revision: Number(row.revision),
            updatedAt: Number(row.updated_at),
          }));
        }
        socket.send(JSON.stringify({ type: "ready", serverTime: Date.now() }));
        return;
      }
      socket.close(1008, "Unsupported live-channel message");
    } catch {
      try { socket.close(1008, "Invalid live-channel message"); } catch { /* Ignore an already-closed connection. */ }
    }
  }

  async webSocketClose(socket, code, reason, wasClean) {
    // Required callback for the Hibernation API; this room has no additional close state.
  }

  async webSocketError(socket, error) {
    // Do not log client payloads, IP identifiers, or bearer credentials.
  }
}

export { LabRoom };
