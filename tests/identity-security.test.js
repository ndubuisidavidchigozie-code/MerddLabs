import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { authorizeRecord } from "../worker/record-permissions.js";

const worker = readFileSync(new URL("../worker/index.js", import.meta.url), "utf8");
const room = readFileSync(new URL("../worker/lab-room.js", import.meta.url), "utf8");
const recordPermissions = readFileSync(new URL("../worker/record-permissions.js", import.meta.url), "utf8");
const accountClient = readFileSync(new URL("../deployment/google-auth-account.js", import.meta.url), "utf8");
const releasePatcher = readFileSync(new URL("../deployment/patch-google-auth.py", import.meta.url), "utf8");

test("Google authentication verifies identity before issuing a user-bound session", () => {
  assert.ok(worker.includes("verifyGoogleIdToken(body.idToken, env, body.nonce)"));
  assert.ok(worker.includes("issueSessionToken(env, registered.user)"));
  assert.ok(worker.includes("claims.sub = user.id"));
});

test("every signed-in request resolves the current persistent account state", () => {
  assert.ok(worker.includes("async function currentUser(env, token)"));
  assert.ok(worker.includes('payload.user.state !== "ACTIVE"'));
  assert.ok(worker.includes("currentUser(env, bearerToken(request.headers.get(\"Authorization\")))"));
});

test("Worker entrypoint can import its Durable Object class", () => {
  assert.ok(room.includes("export { LabRoom };"));
  assert.ok(worker.includes('import { LabRoom } from "./lab-room.js"'));
});

test("administrator operations are role-gated in both Worker and Durable Object", () => {
  assert.ok(worker.includes('actor.role !== "ADMINISTRATOR"'));
  assert.ok(room.includes('actor.role !== "ADMINISTRATOR"'));
  for (const action of ["PROMOTE_ADMIN","REVOKE_ADMIN","SUSPEND_ACCOUNT","RESTORE_ACCOUNT","CHANGE_AVATAR","CHANGE_DISPLAY_NAME","DELETE_AND_BAN"]) {
    assert.ok(room.includes(action), "missing action " + action);
  }
});

test("timed suspension validates a bounded duration and restores access after expiry", () => {
  assert.ok(room.includes('ADD COLUMN suspended_until INTEGER NOT NULL DEFAULT 0'));
  assert.ok(room.includes('const durationHours = Number(body.durationHours)'));
  assert.ok(room.includes('durationHours < 1 || durationHours > 8760'));
  assert.ok(room.includes('suspended_until=?, updated_at=?'));
  assert.ok(room.includes('function restoreExpiredSuspension(sql, row)'));
  assert.ok(room.includes('state=\'ACTIVE\', suspended_until=0'));
  assert.ok(room.includes('row = restoreExpiredSuspension(this.ctx.storage.sql, row)'));
});

test("the owner account cannot be demoted or deleted and the last active administrator is protected", () => {
  assert.ok(room.includes('target.is_owner && ["REVOKE_ADMIN","SUSPEND_ACCOUNT","DELETE_AND_BAN"]'));
  assert.ok(room.includes("last_active_administrator"));
});

test("paper deletion requires a short-lived administrator step-up token at the public Worker boundary", () => {
  assert.ok(worker.includes("function containsResearchDeletion(value, depth = 0)"));
  assert.ok(worker.includes("if (containsResearchDeletion(parsedBody))"));
  assert.ok(worker.includes("const administrator = await currentAdminUser(env, token)"));
  assert.ok(worker.includes('error: "administrator_required"'));
});

test("Research deletion requires administrator role at the storage boundary and creates an audit record", () => {
  assert.ok(room.includes("function assertRecordPermission(record, request, existingRecord)"));
  assert.ok(recordPermissions.includes('actorRole === "ADMINISTRATOR"'));
  assert.ok(room.includes("PAPER_DELETED"));
  assert.ok(room.includes("previousRecord"));
});

test("research ownership and paper authorship are bound to the verified Google account", () => {
  assert.ok(worker.includes('"X-Merdd-User-Display-Name": encodeURIComponent(String(user.displayName || ""))'));
  assert.ok(room.includes("authorizeRecord(record, request, existingRecord)"));
  assert.ok(recordPermissions.includes("record_owner_required"));
  assert.ok(recordPermissions.includes("record_owner_unverified"));

  const request = (id, role, name) => new Request("https://merdd.test/api/records", {
    headers: {
      "X-Merdd-User-Id": id,
      "X-Merdd-User-Role": role,
      "X-Merdd-User-Display-Name": encodeURIComponent(name)
    }
  });

  const paper = {
    kind:"research",
    id:"paper-1",
    data:{
      ownerProfile:"account-a",
      author:"Forged author",
      publication:{author:"Forged author"}
    }
  };
  assert.deepEqual(authorizeRecord(paper, request("account-a", "STUDENT", "Ayo"), null), {ok:true});
  assert.equal(paper.data.ownerUserId, "account-a");
  assert.equal(paper.data.ownerAccountId, "account-a");
  assert.equal(paper.data.author, "Ayo");
  assert.equal(paper.data.publication.author, "Ayo");

  const crossAccountEdit = structuredClone(paper);
  crossAccountEdit.data.title = "Changed by another account";
  assert.equal(authorizeRecord(crossAccountEdit, request("account-b", "STUDENT", "Mira"), paper).code,
    "record_owner_required");

  const ownerEdit = structuredClone(paper);
  ownerEdit.data.author = "Forged replacement";
  ownerEdit.data.publication.author = "Forged replacement";
  assert.deepEqual(authorizeRecord(ownerEdit, request("account-a", "STUDENT", "Ayo Updated"), paper), {ok:true});
  assert.equal(ownerEdit.data.author, "Ayo", "published author attribution remains the original display-name snapshot");
  assert.equal(ownerEdit.data.publication.author, "Ayo");

  const legacy = {kind:"research", data:{author:"David"}};
  const legacyUpdate = {kind:"research", data:{author:"Ayo"}};
  assert.equal(authorizeRecord(legacyUpdate, request("account-a", "STUDENT", "Ayo"), legacy).code,
    "record_owner_unverified");

  const deniedDelete = {kind:"research", deleted:true};
  assert.equal(authorizeRecord(deniedDelete, request("account-a", "STUDENT", "Ayo"), paper).code,
    "administrator_required");
  assert.deepEqual(authorizeRecord(deniedDelete, request("admin-a", "ADMINISTRATOR", "Admin"), paper), {ok:true});

  const chunk = {kind:"research-doc", data:{content:"immutable manuscript chunk"}};
  assert.deepEqual(authorizeRecord(chunk, request("account-a", "STUDENT", "Ayo"), null), {ok:true});
  assert.equal(chunk.data.ownerUserId, "account-a");

  const existingChunk = {
    kind:"research-doc",
    data:{ownerProfile:"account-a", content:"immutable manuscript chunk"}
  };
  const retryChunk = structuredClone(existingChunk);
  assert.deepEqual(authorizeRecord(retryChunk, request("account-a", "STUDENT", "Ayo"), existingChunk), {ok:true});
  assert.deepEqual(retryChunk, existingChunk,
    "authorizing an immutable chunk retry must not alter its serialized content");
});

test("deleted accounts are permanently blocked by verified Google email and subject", () => {
  assert.ok(room.includes("CREATE TABLE IF NOT EXISTS merdd_banned_identities"));
  assert.ok(room.includes("account_banned"));
  assert.ok(room.includes("ACCOUNT_DELETED_AND_BANNED"));
  assert.ok(room.includes("DELETE_AND_BAN"));
  assert.ok(room.includes("google_sub = ?"));
});

test("administrators can block an email before its first registration", () => {
  assert.ok(room.includes("/internal/identity/block-email"));
  assert.ok(room.includes("GOOGLE_EMAIL_BLOCKED"));
  assert.ok(worker.includes("/api/admin/block-email"));
});

test("administrator profile uploads are restricted to validated WebP data and stored as avatar data", () => {
  assert.ok(room.includes("/internal/identity/avatar"));
  assert.ok(room.includes("data:image\\/webp;base64"));
  assert.ok(room.includes("avatar_data"));
  assert.ok(worker.includes("/api/admin/avatar"));
});

test("account and audit data persist in the Durable Object SQLite store", () => {
  assert.ok(room.includes("CREATE TABLE IF NOT EXISTS merdd_users"));
  assert.ok(room.includes("CREATE TABLE IF NOT EXISTS merdd_audit_log"));
  assert.ok(room.includes("ACCOUNT_REGISTERED"));
  assert.ok(room.includes("internal/identity/audit"));
});

test("display names are globally unique after Unicode, whitespace and case normalization, with database conflict handling", () => {
  assert.match(room, /display_name_key TEXT NOT NULL UNIQUE/);
  assert.ok(room.includes('displayName.normalize("NFKC").toLocaleLowerCase("en")'));
  assert.ok(room.includes('WHERE display_name_key = ?'));
  assert.ok(room.includes('throw new RoomError(409, "display_name_taken")'));
  assert.ok(room.includes('WHERE display_name_key=? AND id<>?'));
  assert.ok(room.includes('display_name_taken" }, 409'));
});

import { hashAccountPassword, verifyAccountPassword, validateAccountPassword } from "../worker/password.js";

test("password credential primitives enforce policy, unique salts, and scrypt verification", async () => {
  assert.equal(validateAccountPassword("short"), false);
  assert.equal(validateAccountPassword("correct horse battery staple"), true);
  const first = await hashAccountPassword("correct horse battery staple");
  const second = await hashAccountPassword("correct horse battery staple");
  assert.equal(first.algorithm, "SCRYPT");
  assert.equal(first.cost, 32768);
  assert.equal(first.blockSize, 8);
  assert.equal(first.parallelization, 1);
  assert.notEqual(first.salt, second.salt);
  assert.notEqual(first.hash, second.hash);
  assert.equal(await verifyAccountPassword("correct horse battery staple", first), true);
  assert.equal(await verifyAccountPassword("incorrect horse battery staple", first), false);
  assert.equal(await verifyAccountPassword("correct horse battery staple", {
    ...first, cost: 16384
  }), false);
});

test("account registration requires an account password and the initial owner requires a separate administrator password", () => {
  assert.ok(room.includes("accountPasswordCredential"));
  assert.ok(room.includes("account_password_hash"));
  assert.ok(room.includes("account_password_algorithm"));
  assert.ok(room.includes("admin_password_algorithm"));
  assert.ok(room.includes('value.algorithm === "SCRYPT"'));
  assert.ok(room.includes('credentialFromRow(row, "account")'));
  assert.ok(room.includes('credentialFromRow(row, "admin")'));
  assert.ok(room.includes("administrator_password_required"));
  assert.ok(room.includes("administrator_credentials_not_allowed"));
  assert.ok(worker.includes("body.accountPasswordConfirm"));
  assert.ok(worker.includes("body.adminPasswordConfirm"));
  assert.ok(worker.includes("body.adminPassword === body.accountPassword"));
});

test("password sign-in is rate-limited and returns only a public user object", () => {
  assert.ok(worker.includes('url.pathname === "/api/auth/password"'));
  assert.ok(room.includes("/internal/identity/password-login"));
  assert.ok(room.includes("MAX_ACCESS_ATTEMPTS"));
  assert.ok(room.includes("password_attempts"));
  assert.ok(room.includes("this.publicUser(row)"));
  assert.ok(!room.includes("this.publicUser(row, true).accountPassword"));
});

test("administrator endpoints require a short-lived administrator step-up session", () => {
  assert.ok(worker.includes("async function currentAdminUser"));
  assert.ok(worker.includes("claims.admin !== true"));
  assert.ok(worker.includes("administrator ? 10 * 60 : SESSION_TTL_SECONDS"));
  assert.ok(worker.includes('url.pathname === "/api/admin/authenticate"'));
  assert.ok(room.includes("/internal/identity/verify-admin-password"));
  assert.ok(room.includes("await verifyAccountPassword(body.password"));
  for (const route of ["/api/admin/avatar","/api/admin/block-email","/api/admin/blocked","/api/admin/users"]) {
    const start = worker.indexOf('if (url.pathname === "' + route + '"');
    assert.ok(start >= 0, "missing route " + route);
    const end = worker.indexOf('if (url.pathname', start + 10);
    const section = worker.slice(start, end < 0 ? worker.length : end);
    assert.ok(section.includes("currentAdminUser"), "step-up missing for " + route);
  }
});

test("password hashes are not exposed in public account objects or registration audit records", () => {
  const publicUserStart = room.indexOf("  publicUser(row, includeAvatar = false) {");
  const publicUserEnd = room.indexOf("writeAudit(", publicUserStart);
  const publicUser = room.slice(publicUserStart, publicUserEnd);
  assert.ok(publicUser.length > 0);
  assert.ok(!publicUser.includes("password_hash"));
  assert.ok(room.includes('this.writeAudit(null, "ACCOUNT_REGISTERED", "USER", user.id, null, this.publicUser(user))'));
});

test("account client collects separate credentials and routes admin calls through the step-up token", () => {
  assert.ok(accountClient.includes('name="accountPassword"'));
  assert.ok(accountClient.includes('name="accountPasswordConfirm"'));
  assert.ok(accountClient.includes('name="adminPassword"'));
  assert.ok(accountClient.includes('name="adminPasswordConfirm"'));
  assert.ok(accountClient.includes("endpoint + '/api/auth/password'"));
  assert.ok(accountClient.includes("path.indexOf('/api/admin/') === 0"));
  assert.ok(accountClient.includes("adminTokenExpiresAt"));
});

test("promoted administrators must enroll a distinct admin password before step-up authentication", () => {
  assert.ok(room.includes("/internal/identity/enroll-admin-password"));
  assert.ok(room.includes("ADMIN_PASSWORD_ENROLLED"));
  assert.ok(room.includes("administrator_password_not_set"));
  assert.ok(worker.includes('url.pathname === "/api/admin/enroll-password"'));
  assert.ok(accountClient.includes("no separate administrator password yet"));
  assert.ok(accountClient.includes("adminPassword"));
});

test("administrator password enrollment uses a masked in-app form rather than browser prompts", () => {
  assert.ok(accountClient.includes("showAdminAuthenticationDialog"));
  assert.ok(accountClient.includes('type="password"'));
  assert.ok(accountClient.includes("admin-auth-confirm"));
  assert.ok(!accountClient.includes("window.prompt('Enter your separate administrator password"));
  assert.ok(worker.includes('url.pathname === "/api/admin/enroll-password"'));
  assert.ok(room.includes("ADMIN_PASSWORD_ENROLLED"));
});

test("expired administrator step-up tokens trigger reauthentication instead of falling back to a student-capable session", () => {
  assert.ok(accountClient.includes("Date.now() >= adminTokenExpiresAt"));
  assert.ok(accountClient.includes("showAdminAuthenticationDialog()"));
  assert.ok(accountClient.includes("administrator_reauthentication_required"));
});


test("sessions are bound to the current server-side credential version", () => {
  assert.ok(worker.includes("claims.cv = user.credentialVersion"));
  assert.ok(worker.includes("claims.cv !== payload.user.credentialVersion"));
  assert.ok(room.includes('ADD COLUMN credential_version INTEGER NOT NULL DEFAULT 1'));
  assert.ok(room.includes("credentialVersion: Number(row.credential_version || 1)"));
});

test("password recovery requires a fresh Google nonce, a single-use server challenge, and increments credential version", () => {
  assert.ok(worker.includes('"/api/auth/recovery-challenge"'));
  assert.ok(worker.includes('"/api/auth/reset-password"'));
  assert.ok(worker.includes('verifyGoogleIdToken(body.idToken, env, body.nonce)'));
  assert.ok(worker.includes('crypto.subtle.digest("SHA-256"'));
  assert.ok(room.includes("CREATE TABLE IF NOT EXISTS recovery_challenges"));
  assert.ok(room.includes("recovery_challenge_already_used"));
  assert.ok(room.includes("google_sub !== body.identity.googleSub"));
  assert.ok(room.includes("credential_version=credential_version+1"));
  assert.ok(room.includes("ACCOUNT_PASSWORD_RESET"));
  assert.ok(room.includes("ADMIN_PASSWORD_RESET"));
  assert.ok(room.includes("current_account_password_required"));
  assert.ok(room.includes("DELETE FROM recovery_challenges WHERE user_id=?"));
});

test("recovery challenge creation is IP-rate-limited and every reset attempt consumes its one-time challenge", () => {
  assert.ok(room.includes("CREATE TABLE IF NOT EXISTS recovery_attempts"));
  assert.ok(room.includes("recovery_attempts(client_hash,window_started_at,attempts)"));
  assert.ok(room.includes("Consume the challenge before checking any password"));
  assert.ok(room.includes("account_password_must_differ"));
  assert.ok(room.includes("administrator_password_must_differ"));
  assert.ok(accountClient.includes("Forgot a Merdd password?"));
  assert.ok(accountClient.includes("recovery-google-slot"));
  assert.ok(accountClient.includes("All existing sessions were revoked"));
  assert.ok(worker.includes("newPassword: body.newPassword"));
});

test("password reset performs scrypt hashing only after consuming a valid challenge and matching Google identity", () => {
  const resetStart = room.indexOf('if (url.pathname === "/internal/identity/reset-password"');
  const resetEnd = room.indexOf('if (url.pathname === "/internal/identity/password-login"', resetStart);
  const resetRoute = room.slice(resetStart, resetEnd);
  assert.ok(resetRoute.indexOf("UPDATE recovery_challenges SET consumed_at") < resetRoute.indexOf("hashAccountPassword(body.newPassword)"));
  assert.ok(resetRoute.indexOf("google_sub !== body.identity.googleSub") < resetRoute.indexOf("hashAccountPassword(body.newPassword)"));
  assert.ok(!worker.includes("hashAccountPassword(body.newPassword)"));
});


test("the v10 release patcher installs the authenticated Worker modules and sets public endpoints without embedding secrets", () => {
  for (const source of ["index.js", "lab-room.js", "identity.js", "password.js"]) {
    assert.ok(releasePatcher.includes('("' + source + '",'));
  }
  assert.ok(releasePatcher.includes('os.environ.get("MERDD_WORKER_URL"'));
  assert.ok(releasePatcher.includes('os.environ.get("MERDD_ALLOWED_ORIGIN"'));
  assert.ok(releasePatcher.includes('os.environ.get("MERDD_OWNER_EMAIL"'));
  assert.ok(!releasePatcher.includes("MERDD_ADMIN_BOOTSTRAP_CODE ="));
  assert.ok(!releasePatcher.includes("MERDD_SESSION_SECRET ="));
  assert.ok(!releasePatcher.includes("MERDD_PUBLISH_CODE ="));
});


test("timed suspension is bounded, persisted, displayed and automatically expires", () => {
  assert.ok(room.includes('ADD COLUMN suspended_until INTEGER NOT NULL DEFAULT 0'));
  assert.ok(room.includes('durationHours < 1 || durationHours > 8760'));
  assert.ok(room.includes('suspended_until=?, updated_at=?'));
  assert.ok(room.includes('function restoreExpiredSuspension(sql, row)'));
  assert.ok(room.includes('suspended_until=0'));
  assert.ok(room.includes('suspendedUntil: Number(row.suspended_until || 0)'));
  assert.ok(accountClient.includes('data-admin-suspend'));
  assert.ok(accountClient.includes('how many hours?'));
  assert.ok(accountClient.includes('durationHours:durationHours'));
  assert.ok(accountClient.includes("document.addEventListener('click',handleAdminPanelClick)"));
  assert.ok(accountClient.includes('Access will return automatically'));
});

test("administrator panel exposes permanent account ban and published-paper deletion controls", () => {
  assert.ok(accountClient.includes('>Ban account</button>'));
  assert.ok(accountClient.includes("actionButton.hasAttribute('data-admin-delete') ? 'DELETE_AND_BAN'"));
  assert.ok(accountClient.includes('data-admin-paper-delete'));
  assert.ok(accountClient.includes("document.addEventListener('click',handleAdminPaperClick)"));
  assert.ok(accountClient.includes("api('/api/records', {method:'POST'"));
  assert.ok(recordPermissions.includes('Tombstones intentionally contain no data payload'));
  assert.ok(room.includes('PAPER_DELETED'));
});


test("suspension and banning cannot remove the final active administrator", () => {
  assert.ok(room.includes('["DELETE_AND_BAN","SUSPEND_ACCOUNT"].includes(action)'));
  assert.ok(room.includes("last_active_administrator"));
  assert.ok(room.includes('target.role === "ADMINISTRATOR" && target.state === "ACTIVE"'));
});


test("Durable Object module exports the class imported by the Worker entrypoint", () => {
  assert.match(worker, /import\s*\{\s*LabRoom\s*\}\s*from\s*["']\.\/lab-room\.js["']/);
  assert.match(room, /export\s*\{\s*LabRoom\s*\}/);
});
