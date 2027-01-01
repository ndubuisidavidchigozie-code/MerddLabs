# Applied during the Cloudflare Pages build to the release archive's frontend modules.
from pathlib import Path
import sys

root = Path(sys.argv[1])
sync_path = root / "modules" / "sync.js"
finder_path = root / "modules" / "research-finder.js"

sync = sync_path.read_text(encoding="utf-8")
old_refresh = """  async function refresh() {
    if (!active || !endpoint || !navigator.onLine || !accessToken()) return false;
    try {
      var response = await apiFetch('records');
      if (response.status === 401 || response.status === 403) { accessExpired(); return false; }
      if (!response.ok) return false;
      var payload = await response.json();
      var records = payload && (payload.records || payload.items);
      if (Array.isArray(records)) records.forEach(emitRecord);
      return true;
    } catch (err) { return false; }
  }
"""
new_refresh = """  var lastRefreshError = '';
  async function refresh() {
    lastRefreshError = '';
    if (!active) { lastRefreshError = 'workspace_not_active'; return false; }
    if (!endpoint) { lastRefreshError = 'sync_endpoint_missing'; return false; }
    if (!navigator.onLine) { lastRefreshError = 'browser_reports_offline'; return false; }
    if (!accessToken()) { lastRefreshError = 'session_token_missing'; return false; }
    try {
      var response = await apiFetch('records');
      if (response.status === 401 || response.status === 403) {
        lastRefreshError = 'session_rejected_http_' + response.status;
        accessExpired();
        return false;
      }
      if (!response.ok) {
        lastRefreshError = 'server_http_' + response.status;
        return false;
      }
      var payload;
      try { payload = await response.json(); }
      catch (parseError) { lastRefreshError = 'invalid_server_json'; return false; }
      var records = payload && (payload.records || payload.items);
      if (!Array.isArray(records)) { lastRefreshError = 'invalid_snapshot_response'; return false; }
      records.forEach(emitRecord);
      return true;
    } catch (err) {
      lastRefreshError = err && err.name === 'AbortError' ? 'request_aborted' : 'network_or_cors_error';
      return false;
    }
  }
"""
assert sync.count(old_refresh) == 1, "sync refresh function did not match exactly"
sync = sync.replace(old_refresh, new_refresh, 1)
old_api = """    refresh: refresh,
    getShared: getShared,"""
new_api = """    refresh: refresh,
    getLastRefreshError: function () { return lastRefreshError; },
    getShared: getShared,"""
assert sync.count(old_api) == 1, "sync public API insertion point did not match exactly"
sync = sync.replace(old_api, new_api, 1)
sync_path.write_text(sync, encoding="utf-8")

finder = finder_path.read_text(encoding="utf-8")
old_finder = """        var refreshed = await Promise.race([M.sync.refresh(), new Promise(function (resolve) { window.setTimeout(function () { resolve(null); }, 3000); })]);
        records = libraryRecords(raw);
        M._finderResult = {topic:raw,records:records,incomplete:refreshed !== true,error:refreshed === true ? '' : 'The Merdd shared library could not be refreshed.'};"""
new_finder = """        var refreshed = await Promise.race([M.sync.refresh(), new Promise(function (resolve) { window.setTimeout(function () { resolve(null); }, 15000); })]);
        records = libraryRecords(raw);
        var refreshError = refreshed === true ? '' : refreshed === null ? 'The shared-library request timed out after 15 seconds.' : 'Sync diagnostic: ' + (typeof M.sync.getLastRefreshError === 'function' ? M.sync.getLastRefreshError() : 'refresh_failed');
        M._finderResult = {topic:raw,records:records,incomplete:refreshed !== true,error:refreshError};"""
assert finder.count(old_finder) == 1, "research finder timeout block did not match exactly"
finder = finder.replace(old_finder, new_finder, 1)
finder_path.write_text(finder, encoding="utf-8")
print("Patched shared-library refresh diagnostics and timeout")
