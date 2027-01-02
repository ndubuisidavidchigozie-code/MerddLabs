import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const room = readFileSync(new URL("../worker/lab-room.js", import.meta.url), "utf8");
const schema = readFileSync(new URL("../worker/migrations/0001_research.sql", import.meta.url), "utf8");
const readme = readFileSync(new URL("../README.md", import.meta.url), "utf8");

test("server allowlist contains only Research record kinds", () => {
  const match = room.match(/const ALLOWED_KINDS = new Set\(\[([^\]]+)\]\);/);
  assert.ok(match, "Research allowlist must exist");
  assert.deepEqual([...match[1].matchAll(/"([^"]+)"/g)].map(x => x[1]).sort(), ["research", "research-doc"]);
});

test("snapshot and live broadcasts exclude non-Research records", () => {
  assert.equal((room.match(/WHERE kind IN \('research', 'research-doc'\)/g) || []).length, 2);
  assert.match(room, /message\.kind !== "research" && message\.kind !== "research-doc"/);
});

test("database permits only the two specified Research note states", () => {
  assert.match(schema, /status IN \('Still in Progress','Published'\)/);
  assert.doesNotMatch(schema, /status IN \([^)]*(Private|Shared|Public)/);
});

test("persistent Research schema separates metadata, versions and attachments", () => {
  for (const table of ["research_documents", "research_document_versions", "research_attachments", "research_sync_records", "research_sync_chunks", "research_sync_events", "research_migrations"]) {
    assert.match(schema, new RegExp("CREATE TABLE IF NOT EXISTS " + table + "\\b"));
  }
  assert.match(schema, /object_key TEXT NOT NULL UNIQUE/);
  assert.match(schema, /sha256 TEXT NOT NULL/);
});

test("product scope explicitly keeps non-Research modules local and Quest deferred", () => {
  assert.match(readme, /Research is the only Merdd feature that synchronizes with the server/);
  assert.match(readme, /All other Merdd modules remain device-local/);
  assert.match(readme, /MERDD QUEST is deferred/);
});
