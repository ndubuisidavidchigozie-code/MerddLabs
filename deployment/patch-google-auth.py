from pathlib import Path
import os
import re
import sys
import subprocess

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-google-auth.py <public-directory>")

public = Path(sys.argv[1]).resolve()
google_client_id = os.environ.get("MERDD_GOOGLE_CLIENT_ID", "727015639349-54v5ep9c5dtjp89r6c0ah7msgv1tf70r.apps.googleusercontent.com").strip()
worker_url = os.environ.get("MERDD_WORKER_URL", "https://merdd-lab-sync.david35ij.workers.dev").strip().rstrip("/")
allowed_origin = os.environ.get("MERDD_ALLOWED_ORIGIN", "https://merdd.pages.dev").strip().rstrip("/")
owner_email = os.environ.get("MERDD_OWNER_EMAIL", "david35ij@gmail.com").strip().lower()
if not google_client_id or not worker_url.startswith("https://") or not allowed_origin.startswith("https://") or not owner_email:
    raise SystemExit("Invalid public OAuth, Worker URL, Pages origin, or owner email configuration")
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

# Build a square-cell WebP sprite. Pillow preserves the original artwork proportions
# while centering each source tile in a 384x384 navy cell.
try:
    from PIL import Image, ImageOps
except ImportError as error:
    raise SystemExit("Pillow is required to prepare the avatar sprite. Install it with: python -m pip install Pillow") from error

with Image.open(reference_sheet) as source:
    source = source.convert("RGBA")
    if source.size != (1536, 1536):
        raise SystemExit(f"Unexpected avatar sheet dimensions: {source.size}")
    column_bounds = [(0, 385), (388, 767), (771, 1148), (1152, 1536)]
    row_bounds = [(0, 326), (328, 632), (635, 937), (940, 1235), (1238, 1536)]
    sprite = Image.new("RGBA", (1536, 1920), (10, 14, 23, 255))
    for row, (top, bottom) in enumerate(row_bounds):
        for col, (left, right) in enumerate(column_bounds):
            tile = source.crop((left, top, right, bottom))
            tile = ImageOps.contain(tile, (384, 384), method=Image.Resampling.LANCZOS)
            cell = Image.new("RGBA", (384, 384), (10, 14, 23, 255))
            cell.alpha_composite(tile, ((384 - tile.width) // 2, (384 - tile.height) // 2))
            sprite.alpha_composite(cell, (col * 384, row * 384))
    sprite.convert("RGB").save(avatar_dir / "avatar-symbol-sheet.webp", "WEBP", quality=92, method=6)

# Add the public Google OAuth client ID. This is intentionally not a client secret.
config = public / "config.js"
config_text = config.read_text(encoding="utf-8")
config_text, client_id_count = re.subn(
    r"""(?m)(googleClientId\s*:\s*)["'][^"']*["']""",
    lambda match: match.group(1) + '"' + google_client_id + '"',
    config_text,
)
if client_id_count == 0:
    config_text, insert_count = re.subn(
        r"""(?m)(appName\s*:\s*["']merdd labs["'])""",
        lambda match: match.group(1) + ',\n  googleClientId: "' + google_client_id + '"',
        config_text,
        count=1,
    )
    if insert_count != 1:
        raise SystemExit("Could not find appName setting to install Google client ID")
elif client_id_count != 1:
    raise SystemExit(f"Expected exactly one googleClientId setting, found {client_id_count}")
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
if old_start in s:
    s = s.replace(old_start, new_start)
else:
    # Accommodate small profile-startup edits across release archive versions.
    s, replacements = re.subn(
        r"  function start\(callback\) \{[\s\S]*?\n  \}",
        new_start,
        s,
        count=1,
    )
    if replacements != 1:
        raise SystemExit("Could not locate the profile start function in the release archive")
s = s.replace("  function switchProfile() {\n    if (!ready", "  function switchProfile() {\n    if (M.Account && M.Account.current && M.Account.current()) return false;\n    if (!ready")
s = s.replace("    active = '';\n    ready = false;\n    transitioning = false;", "    active = '';\n    activeDisplayName = '';\n    ready = false;\n    transitioning = false;")
s = s.replace("current:function () { return ready && valid(active) ? active : ''; },", "current:function () { return ready && valid(active) ? activeDisplayName : ''; },")
profiles.write_text(s, encoding="utf-8")

# Replace the legacy local-profile chooser with the Google account onboarding step.
index = public / "index.html"
s = index.read_text(encoding="utf-8")
if './modules/account.js' not in s:
    s = s.replace('<script defer src="./modules/access.js"></script>', '<script defer src="./modules/access.js"></script>\n  <script defer src="./modules/account.js?v=auth-diagnostic-20270102-2"></script>')
else:
    # Force mobile PWAs to fetch the corrected auth client instead of reusing a
    # stale cached module from an earlier staging build.
    s = re.sub(
        r'<script defer src="./modules/account.js(?:\\?[^"]*)?"></script>',
        '<script defer src="./modules/account.js?v=auth-diagnostic-20270102-2"></script>',
        s,
    )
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


# Install the server-verified Google identity and password/RBAC Worker beside the
# release's existing Cloudflare configuration. The public config contains only
# public endpoints and OAuth client ID; all secrets remain Cloudflare secrets.
repo_root = Path(__file__).resolve().parent.parent
worker_source = repo_root / "worker"
cloudflare = root / "cloudflare"
wrangler = cloudflare / "wrangler.toml"
if not wrangler.is_file():
    raise SystemExit(f"Cloudflare Worker configuration not found: {wrangler}")
for source_name, target_name in [
    ("index.js", "worker.js"),
    ("lab-room.js", "lab-room.js"),
    ("identity.js", "identity.js"),
    ("password.js", "password.js"),
    ("record-permissions.js", "record-permissions.js"),
]:
    source = worker_source / source_name
    if not source.is_file():
        raise SystemExit(f"Worker source is missing: {source}")
    (cloudflare / target_name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")

wrangler_text = wrangler.read_text(encoding="utf-8")
wrangler_text = wrangler_text.replace(
    'MERDD_ALLOWED_ORIGIN = "https://replace-with-github-owner.github.io"',
    'MERDD_ALLOWED_ORIGIN = "' + allowed_origin + '"'
)
if 'GOOGLE_CLIENT_ID =' not in wrangler_text:
    wrangler_text = wrangler_text.replace(
        '[vars]\n',
        '[vars]\nGOOGLE_CLIENT_ID = "' + google_client_id + '"\nMERDD_OWNER_EMAIL = "' + owner_email + '"\n'
    )
wrangler.write_text(wrangler_text, encoding="utf-8")

# Configure the static PWA to call the already-created Worker. The Worker must
# still be deployed separately after its required secrets are configured.
config_text = config.read_text(encoding="utf-8")
config_text, endpoint_count = re.subn(
    r'(?m)(syncBaseUrl\s*:\s*)["\'][^"\']*["\']',
    lambda match: match.group(1) + '"' + worker_url + '"',
    config_text,
)
if endpoint_count != 1:
    raise SystemExit(f"Expected exactly one syncBaseUrl setting, found {endpoint_count}")
config.write_text(config_text, encoding="utf-8")

# Include the exact deployment/security checklist with the patched release so
# operators know which values are public variables and which must stay secrets.
setup_guide = repo_root / "deployment" / "GOOGLE-AUTH-RBAC-SETUP.md"
if not setup_guide.is_file():
    raise SystemExit(f"Authentication deployment guide is missing: {setup_guide}")
(cloudflare / "GOOGLE-AUTH-RBAC-SETUP.md").write_text(
    setup_guide.read_text(encoding="utf-8"), encoding="utf-8"
)

personalization_patcher = repo_root / "deployment" / "patch-account-personalization.py"
if not personalization_patcher.is_file():
    raise SystemExit(f"Account-personalization patcher is missing: {personalization_patcher}")
subprocess.run([sys.executable, str(personalization_patcher), str(public)], cwd=repo_root, check=True)

# Final release guard: Merdd 1.0 has no question-based feature surface or shipped
# question/practice modules. Keep source/archive material untouched; clean only
# the extracted public build.
retired_public_assets = [
    "modules/quiz.js",
    "modules/question-bank.js",
    "modules/exam-board-practice.js",
    "modules/practice-center.js",
    "modules/mistake-bank.js",
    "modules/periodic-challenges.js",
    "modules/periodic-challenge-interactions.js",
    "periodic-challenges.css",
    "question-bank.css",
    "practice.css",
    "mistake-bank.css",
    "data/exam-practice.json",
    "data/merdd-quest-seed.json",
    "data/practice-questions.json",
    "data/nigeria-atlas-practice.json",
]
for relative in retired_public_assets:
    target = public / relative
    if target.is_file():
        target.unlink()

index_path = public / "index.html"
index_text = index_path.read_text(encoding="utf-8")
for relative in retired_public_assets:
    asset = "./" + relative
    index_text = re.sub(
        r"<(?:script|link)\b[^>]*(?:src|href)=[\"']" + re.escape(asset) + r"[\"'][^>]*>\s*</script>|"
        r"<link\b[^>]*(?:src|href)=[\"']" + re.escape(asset) + r"[\"'][^>]*>",
        "",
        index_text,
        flags=re.I,
    )
index_text = re.sub(
    r"<button\b[^>]*data-view=[\"'](?:quiz|practice|mistake-bank)[\"'][^>]*>.*?</button>",
    "",
    index_text,
    flags=re.I | re.S,
)
index_path.write_text(index_text, encoding="utf-8")

service_worker = public / "sw.js"
if service_worker.is_file():
    sw_text = service_worker.read_text(encoding="utf-8")
    for relative in retired_public_assets:
        sw_text = re.sub(
            r"(?m)^\s*[\"']\./" + re.escape(relative) + r"[\"']\s*,?\s*$",
            "",
            sw_text,
        )
    service_worker.write_text(sw_text, encoding="utf-8")

# Fail closed after every transformation, not merely before the final build.
for relative in retired_public_assets:
    if (public / relative).exists():
        raise SystemExit("Retired question-based asset remains in Merdd 1.0: " + relative)
# Internal error-boundary module identifiers are not navigation surfaces.
for relative in ["index.html", "app.js", "modules/home.js", "sw.js"]:
    text = (public / relative).read_text(encoding="utf-8").lower()
    if any(term in text for term in [
        "merdd quest", "question archive", "question bank manager",
        "exam practice", 'data-view="quiz"', 'data-view="practice"',
        "mistake bank", "practice centre", "practice center",
    ]):
        raise SystemExit("A retired question-based destination remains in " + relative)

print("Google authentication, account-bound storage, personalized authorship, and question-free Merdd 1.0 build installed.")
