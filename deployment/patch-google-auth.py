from pathlib import Path
import shutil
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-google-auth.py <public-directory>")

public = Path(sys.argv[1]).resolve()
if not (public / "index.html").is_file():
    raise SystemExit(f"public/index.html not found in {public}")
root = public.parent

# Install the account client and the approved avatar symbol sheet from the release archive.
module_source = Path(__file__).with_name("google-auth-account.js")
if not module_source.is_file():
    raise SystemExit("google-auth-account.js must be beside this patch script")
(public / "modules" / "account.js").write_text(module_source.read_text(encoding="utf-8"), encoding="utf-8")
reference_sheet = root / "design-references" / "profile-symbol-sheet-reference.webp"
if not reference_sheet.is_file():
    raise SystemExit("The approved 20-symbol avatar sheet is missing from design-references")
avatar_dir = public / "avatars"
avatar_dir.mkdir(exist_ok=True)

# Build a square-cell SVG sprite without resampling or distorting the supplied artwork.
# Each source tile is 384x307; the SVG preserves its aspect ratio and pads it vertically.
import base64
encoded_sheet = base64.b64encode(reference_sheet.read_bytes()).decode("ascii")
cells = []
for row in range(5):
    for col in range(4):
        x = col * 384
        y = row * 384
        source_x = -col * 384
        source_y = -row * 307
        cells.append(
            f'<svg x="{x}" y="{y}" width="384" height="384" viewBox="0 0 384 307" '
            f'preserveAspectRatio="xMidYMid meet" overflow="hidden">'
            f'<image href="data:image/webp;base64,{encoded_sheet}" x="{source_x}" y="{source_y}" '
            f'width="1536" height="1536" preserveAspectRatio="none"/></svg>'
        )
sprite = (
    '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
    'width="1536" height="1920" viewBox="0 0 1536 1920">'
    + "".join(cells) + '</svg>'
)
(avatar_dir / "avatar-symbol-sheet.svg").write_text(sprite, encoding="utf-8")

# Add the public Google OAuth client ID. This is intentionally not a client secret.
config = public / "config.js"
config_text = config.read_text(encoding="utf-8")
if "googleClientId:" not in config_text:
    config_text = config_text.replace(
        'appName: "merdd labs"',
        'appName: "merdd labs",\n  googleClientId: "727015639349-54v5ep9c5dtjp89r6c0ah7msgv1tf70r.apps.googleusercontent.com"'
    )
config.write_text(config_text, encoding="utf-8")

# The passcode session and the verified Google account session are separate credentials.
access = public / "modules" / "access.js"
s = access.read_text(encoding="utf-8")
s = s.replace("var TOKEN_KEY = 'merdd_access_token';", "var TOKEN_KEY = 'merdd_access_token';\n  var IDENTITY_TOKEN_KEY = 'merdd_identity_token_v1';")
s = s.replace("window.localStorage.removeItem(TOKEN_KEY);", "window.localStorage.removeItem(TOKEN_KEY);\n      window.localStorage.removeItem(IDENTITY_TOKEN_KEY);")
s = s.replace("if (M.Profiles && typeof M.Profiles.clear === 'function') M.Profiles.clear();", "if (M.Profiles && typeof M.Profiles.clear === 'function') M.Profiles.clear();\n    if (M.Account && typeof M.Account.clear === 'function') M.Account.clear();")
s = s.replace("return fetchJson('session', {method: 'GET', headers: {'Authorization': 'Bearer ' + token}});", "return fetchJson('access/session', {method: 'GET', headers: {'Authorization': 'Bearer ' + token}});")
s = s.replace("getToken: function () { return storageGet(TOKEN_KEY); },", "getToken: function () { return storageGet(IDENTITY_TOKEN_KEY); },\n    setIdentitySession: function (token, user) {\n      try { window.localStorage.setItem(IDENTITY_TOKEN_KEY, token); window.localStorage.setItem('merdd_identity_user_v1', JSON.stringify(user)); return true; } catch (error) { return false; }\n    },")
if "access/session" not in s or "IDENTITY_TOKEN_KEY" not in s:
    raise SystemExit("Access module patch did not apply")
access.write_text(s, encoding="utf-8")

# Bind each local workspace namespace to the permanent account ID, not a changeable display name.
profiles = public / "modules" / "profiles.js"
s = profiles.read_text(encoding="utf-8")
s = s.replace("var active = '';\n", "var active = '';\n  var activeDisplayName = '';\n", 1)
s = s.replace("function valid(name) { return PROFILES.indexOf(name) >= 0; }", """function valid(name) {
    if (PROFILES.indexOf(name) >= 0) return true;
    var account = M.Account && typeof M.Account.current === 'function' ? M.Account.current() : null;
    return !!(account && account.id === name);
  }""")
s = s.replace("function activate(name) {", "function activate(name, displayName) {")
s = s.replace("window.localStorage.setItem(LEGACY_PLAYER_KEY, name);", "window.localStorage.setItem(LEGACY_PLAYER_KEY, activeDisplayName);")
s = s.replace("    active = name;\n    ready = true;", "    active = name;\n    activeDisplayName = displayName || name;\n    ready = true;", 1)
old_start = """  function start(callback) {
    onReady = typeof callback === 'function' ? callback : null;
    if (!M.Access || !M.Access.isAuthenticated || !M.Access.isAuthenticated()) return false;
    setFrameLocked(true);
    var saved = '';
    try { saved = window.localStorage.getItem(PROFILE_KEY) || ''; } catch (error) {}
    if (valid(saved)) return activate(saved);
    active = '';
    ready = false;
    renderChooser(chooserMessage);
    return true;
  }"""
new_start = """  function start(callback) {
    onReady = typeof callback === 'function' ? callback : null;
    if (!M.Access || !M.Access.isAuthenticated || !M.Access.isAuthenticated()) return false;
    var account = M.Account && typeof M.Account.current === 'function' ? M.Account.current() : null;
    if (!account || !account.id || !account.displayName) return false;
    setFrameLocked(true);
    return activate(account.id, account.displayName);
  }"""
if old_start not in s:
    raise SystemExit("Profile start block did not match")
s = s.replace(old_start, new_start)
s = s.replace("  function switchProfile() {\n    if (!ready", "  function switchProfile() {\n    if (M.Account && M.Account.current && M.Account.current()) return false;\n    if (!ready")
s = s.replace("    active = '';\n    ready = false;\n    transitioning = false;", "    active = '';\n    activeDisplayName = '';\n    ready = false;\n    transitioning = false;")
s = s.replace("current:function () { return ready && valid(active) ? active : ''; },", "current:function () { return ready && valid(active) ? activeDisplayName : ''; },")
profiles.write_text(s, encoding="utf-8")

# Replace the legacy local-profile chooser with the Google account onboarding step.
index = public / "index.html"
s = index.read_text(encoding="utf-8")
if './modules/account.js' not in s:
    s = s.replace('<script defer src="./modules/access.js"></script>', '<script defer src="./modules/access.js"></script>\n  <script defer src="./modules/account.js"></script>')
s = s.replace('<button class="logout-button profile-switch-button" type="button" data-action="profile-switch" aria-label="Switch workspace profile">Switch profile</button>', '')
index.write_text(s, encoding="utf-8")

app = public / "app.js"
s = app.read_text(encoding="utf-8")
old = """    M.Access.start(function () {
      if (M.Profiles && typeof M.Profiles.start === 'function') M.Profiles.start(enterWorkspace);
      else M.Access.lock();
    });"""
new = """    M.Access.start(function () {
      if (M.Account && typeof M.Account.start === 'function') {
        M.Account.start(function () {
          if (M.Profiles && typeof M.Profiles.start === 'function') {
            if (!M.Profiles.start(enterWorkspace)) M.Access.lock();
          } else M.Access.lock();
        });
      } else M.Access.lock();
    });"""
if old not in s:
    raise SystemExit("App access startup block did not match")
s = s.replace(old, new)
app.write_text(s, encoding="utf-8")

print("Google account onboarding, account-bound local profiles, and avatar sheet installed.")
