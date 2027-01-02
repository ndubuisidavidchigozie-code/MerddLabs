from pathlib import Path
import os
import re
import json
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "Merdd-Labs-v10-release-candidate.zip"
PATCHER = ROOT / "deployment" / "patch-google-auth.py"
CLEANUP_PATCHER = ROOT / "deployment" / "patch-single-creator-cleanup.py"
ACCOUNT_CLIENT = ROOT / "deployment" / "google-auth-account.js"
WORKER = ROOT / "worker"

if not ARCHIVE.is_file():
    raise SystemExit("Tracked v10 release archive is missing")
if not ACCOUNT_CLIENT.is_file():
    raise SystemExit("Google account client source is missing")
if not CLEANUP_PATCHER.is_file():
    raise SystemExit("Single-workspace cleanup patcher is missing")

with tempfile.TemporaryDirectory(prefix="merdd-v10-auth-") as temp:
    temp_path = Path(temp)
    with zipfile.ZipFile(ARCHIVE) as archive:
        archive.extractall(temp_path)
    public = temp_path / "merdd-phase4" / "public"
    if not (public / "index.html").is_file():
        raise SystemExit("Expected public/index.html in v10 archive")
    cleanup = subprocess.run(
        [sys.executable, str(CLEANUP_PATCHER), str(public)],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if cleanup.returncode:
        print(cleanup.stdout)
        print(cleanup.stderr, file=sys.stderr)
        raise SystemExit(cleanup.returncode)
    result = subprocess.run(
        [sys.executable, str(PATCHER), str(public)],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if result.returncode:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(result.returncode)
    personalization = subprocess.run(
        ["node", str(ROOT / "tests" / "account-personalization.test.js"), str(public)],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )

    with zipfile.ZipFile(ARCHIVE) as archive:
        original_legal = archive.read("merdd-phase4/public/modules/legal.js")
    legal_path = public / "modules" / "legal.js"
    if legal_path.read_bytes() != original_legal:
        raise SystemExit("Legal Notice, Privacy Policy or Terms of Use was altered by the cleanup pipeline")
    legal_text = legal_path.read_text(encoding="utf-8")
    sync_text = (public / "modules" / "sync.js").read_text(encoding="utf-8")
    if "This paper belongs to a different Merdd account." not in sync_text:
        raise SystemExit("Account-ownership sync error does not have clear user-facing copy")
    if "record_owner_unverified" not in sync_text or "administrator_required" not in sync_text:
        raise SystemExit("Research ownership and deletion errors are not mapped in the sync client")
    if "A legacy Research sync upload was rejected" in sync_text or "Reconnecting to Lab..." in sync_text:
        raise SystemExit("Obsolete sync wording remains in the application")
    copyright_notice = "© NDUBUISI DAVID CHIGOZIE. All rights reserved, subject to applicable law and the respective rights of third-party content owners."
    if legal_text.count(copyright_notice) < 2:
        raise SystemExit("The requested copyright notice is not present in both Legal Notice and Privacy Policy")
    if any(label in legal_text for label in ["Draft awaiting approval", "Documents are not approved", "Not approved for use"]):
        raise SystemExit("An obsolete legal approval warning remains in the document UI")
    if personalization.returncode:
        print(personalization.stdout)
        print(personalization.stderr, file=sys.stderr)
        raise SystemExit(personalization.returncode)

    projectile_lab = (public / "modules" / "projectile-lab.js").read_text(encoding="utf-8")
    projectile_content = (public / "modules" / "projectile-content.js").read_text(encoding="utf-8")
    pendulum_lab = (public / "modules" / "pendulum-lab.js").read_text(encoding="utf-8")
    pendulum_content = (public / "modules" / "pendulum-content.js").read_text(encoding="utf-8")
    wave_lab = (public / "modules" / "wave-lab.js").read_text(encoding="utf-8")
    wave_content = (public / "modules" / "wave-content.js").read_text(encoding="utf-8")
    for name, source in [
        ("Projectile lab", projectile_lab),
        ("Projectile content", projectile_content),
        ("Pendulum lab", pendulum_lab),
        ("Pendulum content", pendulum_content),
        ("Wave lab", wave_lab),
        ("Wave content", wave_content),
    ]:
        if re.search(r"practice|quiz", source, re.I):
            raise SystemExit(name + " still contains a standalone practice-question feature")
    if re.search(r"challenge|practice|quiz", projectile_lab + projectile_content, re.I):
        raise SystemExit("Projectile challenge/question system remains in Merdd 1.0")
    if re.search(r"challenge|practice|quiz", pendulum_lab + pendulum_content, re.I):
        raise SystemExit("Pendulum challenge/question system remains in Merdd 1.0")
    if "renderGuided" not in projectile_lab or "renderGuided" not in pendulum_lab or "renderGuided" not in wave_lab:
        raise SystemExit("Removing question panels damaged a guided simulation workflow")
    if "Content.challenges" not in wave_lab or "challenges:" not in wave_content:
        raise SystemExit("Wave lab's non-question simulation tasks were unintentionally removed")
    anatomy = (public / "modules" / "anatomy.js").read_text(encoding="utf-8")
    science_ui = (public / "modules" / "science-ui.js").read_text(encoding="utf-8")
    science_engine = (public / "modules" / "science-engine.js").read_text(encoding="utf-8")
    anatomy_data = json.loads((public / "data" / "anatomy-structures.json").read_text(encoding="utf-8"))
    if re.search(r"quiz|question|jambRelevance|quizFunction|anatomy-jamb", anatomy, re.I):
        raise SystemExit("Anatomy knowledge-check or exam-board feature remains in Merdd 1.0")
    if '"quizFunction"' in json.dumps(anatomy_data) or '"jambRelevance"' in json.dumps(anatomy_data):
        raise SystemExit("Retired anatomy quiz or exam-board data remains in Merdd 1.0")
    if re.search(r"practice|question|quiz|mistake", science_ui, re.I):
        raise SystemExit("Science question-practice UI remains in Merdd 1.0")
    if re.search(r"practice|question|quiz", science_engine, re.I):
        raise SystemExit("Science question generator remains in Merdd 1.0")
    if "anatomy-flashcard" not in anatomy or "science-solve" not in science_ui:
        raise SystemExit("Removing question features damaged Anatomy flashcards or Science solvers")
    if re.search(r"\.anatomy-(?:quiz|answer|question|jamb)", (public / "anatomy.css").read_text(encoding="utf-8")):
        raise SystemExit("Retired Anatomy quiz styling remains in Merdd 1.0")
    if re.search(r"\.science-(?:practice|question|mistakes)", (public / "scientific-tools.css").read_text(encoding="utf-8")):
        raise SystemExit("Retired Science practice styling remains in Merdd 1.0")
    games = (public / "modules" / "games.js").read_text(encoding="utf-8")
    if re.search(r"quiz|question|periodic-start|periodic-answer|periodic-next|formula match|M\.periodicGame|M\.formulaGame|M\.gameMode", games, re.I):
        raise SystemExit("Periodic-table quiz or formula game remains in Merdd 1.0")
    if "M.views.play = periodicExplorerView" not in games:
        raise SystemExit("Periodic-table reference explorer is not the only Play route")
    for retired in [
        "modules/periodic-challenges.js",
        "modules/periodic-challenge-interactions.js",
        "periodic-challenges.css",
    ]:
        if (public / retired).exists():
            raise SystemExit("Retired periodic quiz asset remains: " + retired)
    atlas = (public / "modules" / "maps.js").read_text(encoding="utf-8")
    if re.search(r"quiz|question|nigeriaAtlasPractice|atlasQuiz|challenge|practice", atlas, re.I):
        raise SystemExit("Question-based Atlas feature remains in the Merdd 1.0 build")
    if (public / "data" / "nigeria-atlas-practice.json").exists():
        raise SystemExit("Retired Atlas question data remains in the Merdd 1.0 build")
    if "nigeria-atlas-practice.json" in (public / "sw.js").read_text(encoding="utf-8"):
        raise SystemExit("Retired Atlas question data remains in the offline cache")
    if re.search(r"\.atlas-(?:map-hint|quiz|performance)", (public / "maps.css").read_text(encoding="utf-8")):
        raise SystemExit("Retired Atlas quiz styling remains in the Merdd 1.0 build")
    # Static interaction audit: every literal control identifier in the shipped
    # HTML/JS must have a registered handler or view. Dynamic prefixes are skipped.
    ui_sources = {}
    for source_path in list(public.rglob("*.js")) + list(public.rglob("*.html")):
        ui_sources[str(source_path.relative_to(public))] = source_path.read_text(encoding="utf-8")
    registries = {
        "data-action": ["actions"],
        "data-submit": ["submitActions", "submits"],
        "data-change": ["changeActions", "changes"],
        "data-input": ["inputActions", "inputs"],
        "data-view": ["views"],
    }
    for attribute, aliases in registries.items():
        registered = set()
        for source in ui_sources.values():
            for alias in aliases:
                registered.update(
                    match.group(1)
                    for match in re.finditer(
                        r"(?:M\.)?" + alias + r"\[['\"]([^'\"]+)['\"]\]\s*=",
                        source,
                    )
                )
                registered.update(
                    match.group(1)
                    for match in re.finditer(
                        r"(?:M\.)?" + alias + r"\.([A-Za-z_$][\w$]*)\s*=",
                        source,
                    )
                )
        declared = set()
        for source in ui_sources.values():
            for match in re.finditer(
                attribute + r"\s*=\s*['\"]([^'\"]+)['\"]",
                source,
            ):
                value = match.group(1)
                if re.search(r"[\\$+{}]", value) or value.endswith("-"):
                    continue
                declared.add(value)
        missing = sorted(declared - registered)
        if missing:
            raise SystemExit(
                "Unregistered " + attribute + " handler(s) in Merdd 1.0: "
                + ", ".join(missing)
            )

    account_ui = (public / "modules" / "account.js").read_text(encoding="utf-8")
    for control in [
        "data-admin-paper-delete",
        "function handleAdminPaperClick(event)",
        "data-admin-suspend",
        "data-admin-delete",
        "durationHours",
        "Ban account",
        "Delete paper",
    ]:
        if control not in account_ui:
            raise SystemExit("Administrator control missing from the patched Merdd 1.0 UI: " + control)
    if "document.addEventListener('click',handleAdminPaperClick)" not in account_ui:
        raise SystemExit("Published-paper delete button is not connected to its click handler")
    if "document.addEventListener('click',handleAdminPanelClick)" not in account_ui:
        raise SystemExit("Account administration buttons are not connected to their click handler")
    if "path.indexOf('/api/admin/') === 0 || path === '/api/records'" not in account_ui:
        raise SystemExit("Paper moderation does not require the administrator step-up token")

    release = public.parent
    expected = {
        release / "cloudflare" / "worker.js": WORKER / "index.js",
        release / "cloudflare" / "lab-room.js": WORKER / "lab-room.js",
        release / "cloudflare" / "identity.js": WORKER / "identity.js",
        release / "cloudflare" / "password.js": WORKER / "password.js",
        release / "cloudflare" / "record-permissions.js": WORKER / "record-permissions.js",
    }
    for destination, source in expected.items():
        if not destination.is_file() or destination.read_bytes() != source.read_bytes():
            raise SystemExit(f"Worker module missing or stale after patch: {destination.name}")

    # Merdd 1.0 contains no question-based destination or public question-bank assets.
    retired_question_assets = [
        "modules/quiz.js", "modules/question-bank.js", "modules/exam-board-practice.js",
        "modules/practice-center.js", "modules/mistake-bank.js",
        "question-bank.css", "practice.css", "mistake-bank.css",
        "data/exam-practice.json", "data/merdd-quest-seed.json",
    ]
    for rel in retired_question_assets:
        if (public / rel).exists():
            raise SystemExit("Retired question-based asset remains in Merdd 1.0: " + rel)
    # Error-boundaries retains internal module identifiers for diagnostics; it is not a navigation surface.
    for rel in ["index.html", "app.js", "modules/home.js", "sw.js"]:
        source = (public / rel).read_text(encoding="utf-8").lower()
        terms = ["merdd quest", "question archive", "question bank manager", "exam practice", 'data-view="quiz"']
        matches = [(line_no, line.strip()) for line_no, line in enumerate(source.splitlines(), 1)
                   if any(term in line for term in terms)]
        if matches:
            raise SystemExit("A retired question-based destination remains in " + rel + ": " + repr(matches[:20]))

    config = (public / "config.js").read_text(encoding="utf-8")
    if 'syncBaseUrl: "https://merdd-lab-sync.david35ij.workers.dev"' not in config:
        raise SystemExit("The v10 frontend is not configured for the auth/sync Worker")
    if "googleClientId:" not in config:
        raise SystemExit("The public Google OAuth client ID was not installed")
    for secret_name in ["MERDD_SESSION_SECRET", "MERDD_PUBLISH_CODE", "MERDD_ADMIN_BOOTSTRAP_CODE"]:
        if secret_name in config:
            raise SystemExit(f"A Worker secret name leaked into frontend config: {secret_name}")
    wrangler = (release / "cloudflare" / "wrangler.toml").read_text(encoding="utf-8")
    for required in [
        'MERDD_ALLOWED_ORIGIN = "https://merdd.pages.dev"',
        'GOOGLE_CLIENT_ID = "',
        'MERDD_OWNER_EMAIL = "',
    ]:
        if required not in wrangler:
            raise SystemExit(f"Missing Worker configuration: {required}")
    for secret_name in ["MERDD_SESSION_SECRET", "MERDD_PUBLISH_CODE", "MERDD_ADMIN_BOOTSTRAP_CODE"]:
        if secret_name in wrangler:
            raise SystemExit(f"A Worker secret was written into wrangler.toml: {secret_name}")
    setup_guide = release / "cloudflare" / "GOOGLE-AUTH-RBAC-SETUP.md"
    if not setup_guide.is_file():
        raise SystemExit("The authentication deployment guide was not included in the patched release")
    guide_text = setup_guide.read_text(encoding="utf-8")
    for required_secret in ["MERDD_SESSION_SECRET", "MERDD_PUBLISH_CODE", "MERDD_ADMIN_BOOTSTRAP_CODE"]:
        if required_secret not in guide_text:
            raise SystemExit(f"Deployment guide omits required secret: {required_secret}")
    if "students choose only from the supplied preset avatar symbols" not in guide_text:
        raise SystemExit("Deployment guide must specify preset-only avatars for students")
    if "administrators can upload a profile picture from their device gallery" not in guide_text:
        raise SystemExit("Deployment guide must specify gallery uploads for administrators")
    account_client = public / "modules" / "account.js"
    if not account_client.is_file():
        raise SystemExit("Account client was not installed")
    account_text = account_client.read_text(encoding="utf-8")
    if "var details = ' (HTTP '" in account_text or "message += details" in account_text:
        raise SystemExit("Technical HTTP and diagnostic metadata must not be shown to users")
    if "account_password_required:'Enter your Merdd account password to continue.'" not in account_text:
        raise SystemExit("The account-password-required message is not human-readable")
    if "authentication_unavailable:'Merdd could not complete sign-in right now." not in account_text:
        raise SystemExit("The authentication-unavailable message is missing its plain-language explanation")
    for required_ui in ["function renderAvatarOptions()", "Choose your avatar", "Upload my profile picture", "Remove picture", "function handleAdminImageRemove()", "width:42px!important", 'type="file" accept="image/png,image/jpeg,image/webp"', "/api/admin/avatar"]:
        if required_ui not in account_text:
            raise SystemExit(f"Account client is missing the expected role-specific avatar flow: {required_ui}")
    room_text = (release / "cloudflare" / "lab-room.js").read_text(encoding="utf-8")
    if "const allowedAvatars = new Set(" not in room_text or "!allowedAvatars.has(avatarId)" not in room_text:
        raise SystemExit("Worker does not restrict student registration to the preset avatar IDs")
    if 'data !== "" && !/^data:image\\/webp;base64,' not in room_text:
        raise SystemExit("Worker does not support securely clearing an uploaded profile image")
    if "avatar_data=NULL" not in room_text:
        raise SystemExit("Selecting a preset avatar does not clear the previous uploaded image")
    worker_text = (release / "cloudflare" / "worker.js").read_text(encoding="utf-8")
    admin_avatar_route = 'if (url.pathname === "/api/admin/avatar")'
    route_start = worker_text.find(admin_avatar_route)
    route_end = worker_text.find('if (url.pathname === "/api/admin/block-email")', route_start)
    route = worker_text[route_start:route_end] if route_start >= 0 and route_end > route_start else ""
    if 'currentAdminUser(env,bearerToken(request.headers.get("Authorization")))' not in route or 'actor.role !== "ADMINISTRATOR"' not in route:
        raise SystemExit("Gallery image upload is not protected by active administrator authentication")
    if not (public / "avatars" / "avatar-symbol-sheet.webp").is_file():
        raise SystemExit("Avatar sprite was not generated")

    js_files = list(public.rglob("*.js")) + list((release / "cloudflare").glob("*.js"))
    failures = []
    for path in js_files:
        check = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
        if check.returncode:
            failures.append((str(path.relative_to(release)), check.stderr))
    if failures:
        for path, error in failures:
            print(f"Syntax error in {path}:\n{error}", file=sys.stderr)
        raise SystemExit(f"{len(failures)} JavaScript syntax checks failed")

# Verify the patcher can target an isolated preview without inheriting production endpoints.
with tempfile.TemporaryDirectory(prefix="merdd-v10-staging-") as temp:
    temp_path = Path(temp)
    with zipfile.ZipFile(ARCHIVE) as archive:
        archive.extractall(temp_path)
    public = temp_path / "merdd-phase4" / "public"
    staging_env = os.environ.copy()
    staging_env.update({
        "MERDD_GOOGLE_CLIENT_ID": "staging-client-id.apps.googleusercontent.com",
        "MERDD_WORKER_URL": "https://merdd-auth-staging.david35ij.workers.dev",
        "MERDD_ALLOWED_ORIGIN": "https://feature-google-auth-rbac.merdd.pages.dev",
        "MERDD_OWNER_EMAIL": "owner@example.test",
    })
    cleanup = subprocess.run(
        [sys.executable, str(CLEANUP_PATCHER), str(public)],
        cwd=ROOT,
        env=staging_env,
        text=True,
        capture_output=True,
    )
    if cleanup.returncode:
        print(cleanup.stdout)
        print(cleanup.stderr, file=sys.stderr)
        raise SystemExit(cleanup.returncode)
    result = subprocess.run(
        [sys.executable, str(PATCHER), str(public)],
        cwd=ROOT,
        env=staging_env,
        text=True,
        capture_output=True,
    )
    if result.returncode:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(result.returncode)
    config = (public / "config.js").read_text(encoding="utf-8")
    wrangler = (public.parent / "cloudflare" / "wrangler.toml").read_text(encoding="utf-8")
    for required in [
        'googleClientId: "staging-client-id.apps.googleusercontent.com"',
        'syncBaseUrl: "https://merdd-auth-staging.david35ij.workers.dev"',
    ]:
        if required not in config:
            raise SystemExit(f"Staging frontend configuration missing: {required}")
    for required in [
        'MERDD_ALLOWED_ORIGIN = "https://feature-google-auth-rbac.merdd.pages.dev"',
        'GOOGLE_CLIENT_ID = "staging-client-id.apps.googleusercontent.com"',
        'MERDD_OWNER_EMAIL = "owner@example.test"',
    ]:
        if required not in wrangler:
            raise SystemExit(f"Staging Worker configuration missing: {required}")

print("v10 authentication and personalization integration passed: account client, account-scoped storage, authorship, feature removal, Worker modules, config and JavaScript syntax.")
