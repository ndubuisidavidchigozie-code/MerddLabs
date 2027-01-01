const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const local = new Map();
const localStorage = {
  getItem(k) { return local.has(k) ? local.get(k) : null; },
  setItem(k, v) { local.set(k, String(v)); },
  removeItem(k) { local.delete(k); }
};
const document = {
  getElementById() { return null; },
  addEventListener() {},
  querySelector() { return null; }
};
class FakeSocket {
  constructor() { this.readyState = 0; this.onopen = this.onmessage = this.onclose = this.onerror = null; }
  send() {}
  close() { this.readyState = 3; }
}
FakeSocket.OPEN = 1;
FakeSocket.CONNECTING = 0;

const server = new Map();
let signalFirstPost;
const firstPostSignal = new Promise(resolve => { signalFirstPost = resolve; });
let releaseFirstPost;
const firstPostGate = new Promise(resolve => { releaseFirstPost = resolve; });
let postCount = 0;
let holdFirstPost = true;

function response(status, body) {
  return { status, ok: status >= 200 && status < 300, headers: { get() { return null; } }, json: async () => body };
}
function envelope(record, revision) {
  return {
    type: 'record',
    kind: record.kind,
    id: record.id,
    record: { kind: record.kind, id: record.id, ...(record.deleted ? { deleted: true } : { data: record.data }) },
    revision,
    updatedAt: Date.now()
  };
}

const window = {
  Merdd: {},
  MERDD_CONFIG: { syncBaseUrl: 'https://sync.example.test' },
  localStorage,
  addEventListener() {},
  clearTimeout,
  setTimeout,
  clearInterval,
  setInterval,
  fetch: async (_url, options = {}) => {
    const method = String(options.method || 'GET').toUpperCase();
    if (method === 'GET') return response(200, { records: Array.from(server.values()) });
    if (method !== 'POST') return response(405, {});
    const posted = JSON.parse(options.body);
    postCount++;
    const key = posted.kind + ':' + posted.id;
    const current = server.get(key);
    const revision = current ? current.revision : 0;
    if (Number(posted.baseRevision) !== revision) {
      return response(409, { error: 'revision_conflict', current: current || null });
    }
    const accepted = envelope(posted, revision + 1);
    server.set(key, accepted);
    if (holdFirstPost && postCount === 1) {
      signalFirstPost();
      await firstPostGate;
      holdFirstPost = false;
    }
    return response(200, accepted);
  },
  WebSocket: FakeSocket,
  location: { href: 'https://merdd.pages.dev/' },
  indexedDB: {}
};

const M = window.Merdd;
M.Profiles = {
  current: () => 'David',
  storageKey: (profile, key) => 'merdd_profile_v1_' + profile + '_' + key
};
M.Access = { getToken: () => 'test-session-token' };
M.ResearchDocs = {
  sanitizeHtml: value => String(value),
  fromLegacy: () => null,
  all: async () => [],
  plainText: html => String(html)
};
M.store = {
  read(key, fallback) {
    const raw = localStorage.getItem('merdd_profile_v1_David_' + key);
    if (raw === null) return fallback;
    try { return JSON.parse(raw); } catch { return fallback; }
  },
  write(key, value) {
    localStorage.setItem('merdd_profile_v1_David_' + key, JSON.stringify(value));
    return true;
  },
  remove(key) {
    localStorage.removeItem('merdd_profile_v1_David_' + key);
    return true;
  }
};
M.toast = () => {};
M.escape = value => String(value);

const sandbox = {
  window,
  document,
  navigator: { onLine: true },
  WebSocket: FakeSocket,
  Headers,
  URL,
  TextEncoder,
  TextDecoder,
  Date,
  Math,
  Promise,
  Array,
  Object,
  String,
  Number,
  JSON,
  RegExp,
  Error,
  console,
  setTimeout,
  clearTimeout,
  setInterval,
  clearInterval
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), sandbox);

(async () => {
  M.sync.start();
  await new Promise(resolve => setTimeout(resolve, 20));

  const draft = {
    kind: 'research',
    id: 'paper-race',
    baseRevision: 0,
    data: { title: 'Paper race', status: 'draft', publicationState: 'still-in-progress' }
  };
  assert.strictEqual(M.sync.enqueue(draft), true);
  await firstPostSignal;

  const published = {
    kind: 'research',
    id: 'paper-race',
    baseRevision: 0,
    data: {
      title: 'Paper race',
      status: 'published',
      publicationState: 'published',
      publication: { state: 'published', citationId: 'MERDD-2027-ABCDEF12' }
    }
  };
  assert.strictEqual(M.sync.enqueue(published), true);

  // Simulate a live server echo arriving before the HTTP acknowledgement.
  assert.strictEqual(await M.sync.refresh(), true);
  assert.strictEqual(M.sync.getConflicts().length, 0, 'a same-device server echo must not create a false conflict');

  releaseFirstPost();
  for (let i = 0; i < 100 && M.sync.getQueue().length; i++) {
    await new Promise(resolve => setTimeout(resolve, 10));
  }
  assert.strictEqual(M.sync.getQueue().length, 0, 'the local publish queue should drain');
  assert.strictEqual(M.sync.getConflicts().length, 0, 'the publish sequence should finish without a conflict prompt');

  const finalRecord = server.get('research:paper-race');
  assert.strictEqual(finalRecord.revision, 2);
  assert.strictEqual(finalRecord.record.data.status, 'published');
  assert.strictEqual(postCount, 2, 'the draft and final Published write should be accepted in revision order');

  // A genuinely stale write from another device must still be rejected.
  const stale = {
    kind: 'research',
    id: 'paper-race',
    baseRevision: 1,
    data: { title: 'Stale paper edit', status: 'draft' }
  };
  assert.strictEqual(M.sync.enqueue(stale), true);
  for (let i = 0; i < 100 && M.sync.getConflicts().length === 0; i++) {
    await new Promise(resolve => setTimeout(resolve, 10));
  }
  assert.strictEqual(M.sync.getConflicts().length, 1, 'a genuine stale write must remain protected');
  assert.strictEqual(M.sync.getConflicts()[0].remote.revision, 2);

  M.sync.stop();
  console.log('PASS research publish race: own live echo is not misclassified; final Published write rebases after acknowledgement; genuine stale write still produces a protected conflict.');
})().catch(error => {
  console.error(error);
  process.exit(1);
});
