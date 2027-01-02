'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const publicDir = path.resolve(process.argv[2] || '');
if (!fs.existsSync(path.join(publicDir, 'modules', 'profiles.js'))) {
  throw new Error('Pass the patched public directory as the first argument.');
}

const data = new Map();
const localStorage = {
  get length() { return data.size; },
  getItem(key) { return data.has(String(key)) ? data.get(String(key)) : null; },
  setItem(key, value) { data.set(String(key), String(value)); },
  removeItem(key) { data.delete(String(key)); },
  key(index) { return Array.from(data.keys())[index] || null; },
  clear() { data.clear(); }
};
let user = {id:'google-sub-123', displayName:'Ayo'};
const window = {
  localStorage,
  navigator:{locks:null},
  location:{hostname:'localhost', pathname:'/'},
  console,
  addEventListener() {},
  crypto:{randomUUID:() => 'uuid-test'},
  Merdd:{
    Access:{isAuthenticated:() => true, setWorkspaceLocked() {}},
    Account:{current:() => user},
    sync:{onRecord() {}, onConflictResolved() {}, profileChanged() {}},
    toast() {}
  }
};
const document = {
  getElementById() { return null; },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement() { return {setAttribute() {}, appendChild() {}, remove() {}, focus() {}}; },
  body:{appendChild() {}}
};
window.Merdd.store = {
  read(key, fallback) {
    const raw = localStorage.getItem(key);
    if (raw === null) return fallback;
    try { return JSON.parse(raw); } catch (_) { return fallback; }
  },
  write(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; } catch (_) { return false; }
  },
  remove(key) { localStorage.removeItem(key); return true; }
};

const context = {
  window, document, console, Promise, Date, JSON, Object, Array, String, Math, RegExp,
  Number, Boolean, Map, Set, Uint8Array, Error, URL, parseInt, parseFloat,
  setTimeout, clearTimeout
};
function load(relative) {
  const filename = path.join(publicDir, relative);
  vm.runInNewContext(fs.readFileSync(filename, 'utf8'), context, {filename});
}

load('modules/profiles.js');
const M = window.Merdd;
assert.equal(M.Profiles.start(() => {}), true, 'Google account should open its workspace');
assert.equal(M.Profiles.current(), 'Ayo', 'display name should be used for personalization');
assert.equal(M.Profiles.currentId(), 'google-sub-123', 'immutable Google account ID should be used for storage');
assert.equal(M.Profiles.switchProfile, undefined, 'profile switching must not be exposed');
assert.equal(M.Profiles.stage, undefined, 'legacy profile chooser must not be exposed');
assert.equal(M.actions['profile-select'], undefined, 'legacy profile selection action must not be exposed');

const paperA = {
  id:'paper-a', title:'Account-scoped paper', author:'Ayo',
  ownerProfile:'google-sub-123', ownerAccountId:'google-sub-123'
};
assert.equal(M.store.write('merdd_articles', [paperA]), true, 'paper should save under the account ID');
assert.equal(JSON.stringify(M.store.read('merdd_articles', [])), JSON.stringify([paperA]),
  'saved paper should be readable by the same account');

assert.equal(M.store.write('merdd_articles', [{
  id:'wrong-owner', title:'Must not be adopted by display name',
  author:'Ayo', ownerProfile:'Ayo'
}]), false, 'display name must never be treated as proof of account ownership');
assert.equal(JSON.stringify(M.store.read('merdd_articles', [])), JSON.stringify([paperA]),
  'a rejected cross-account write must not overwrite the existing paper');

M.Profiles.clear();
user = {id:'google-sub-456', displayName:'Mira'};
assert.equal(M.Profiles.start(() => {}), true);
assert.equal(M.Profiles.current(), 'Mira');
assert.equal(M.Profiles.currentId(), 'google-sub-456');
assert.equal(M.store.read('merdd_articles', []).length, 0,
  'a second Google account must not see the first account’s local papers');

const paperB = {
  id:'paper-b', title:'Second account paper', author:'Mira',
  ownerProfile:'google-sub-456', ownerAccountId:'google-sub-456'
};
assert.equal(M.store.write('merdd_articles', [paperB]), true);
M.Profiles.clear();
user = {id:'google-sub-123', displayName:'Ayo'};
assert.equal(M.Profiles.start(() => {}), true);
assert.equal(JSON.stringify(M.store.read('merdd_articles', [])), JSON.stringify([paperA]),
  'switching Google accounts must restore only the matching account’s papers');

load('modules/flashcards-store.js');
assert.equal(M.flashcardStore.activeProfile(), 'google-sub-123',
  'flashcards must use the stable Google account ID');
assert.deepEqual(Array.from(M.flashcardStore.profiles()), ['google-sub-123'],
  'flashcards must not expose legacy David/Mercy profile choices');

load('modules/research-publication.js');
assert.equal(M.ResearchPublication.validAuthor('Ayo'), true,
  'the selected display name must be accepted as the current paper author');
assert.equal(M.ResearchPublication.validAuthor('David'), false,
  'a fixed legacy name must not be accepted for another account');

console.log('Account personalization and data-isolation tests passed.');
