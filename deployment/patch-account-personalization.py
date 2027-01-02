#!/usr/bin/env python3
from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-account-personalization.py <public-directory>")

root = Path(sys.argv[1]).resolve()
if not (root / "index.html").is_file():
    raise SystemExit("public/index.html is missing")

def read(rel):
    path = root / rel
    if not path.is_file():
        raise SystemExit("Required application source is missing: " + rel)
    return path.read_text(encoding="utf-8")

def write(rel, value):
    (root / rel).write_text(value, encoding="utf-8")

def replace_required(source, old, new, label, expected=1):
    count = source.count(old)
    if count != expected:
        raise SystemExit(f"{label}: expected {expected} occurrence(s), found {count}")
    return source.replace(old, new)

def patch_profiles():
    s = read("modules/profiles.js")

    # The old single-workspace patch merged David/Mercy records and deleted keys
    # containing streak, league or certificate. Keep those legacy values untouched.
    s, helper_count = re.subn(
        r"(?ms)^  function retiredProfileName\(\) \{.*?^  function normalizeArticles\(items\) \{[^\n]*\}\n",
        "",
        s,
        count=1,
    )
    s = s.replace("  migrateRetiredStorage();\n", "")
    s = s.replace("var legacy = normalizeArticles(rawRead('merdd_articles', []));",
                  "var legacy = rawRead('merdd_articles', []);")
    s = s.replace("var sharedSaved = normalizeArticles(rawRead(SHARED_ARTICLES_KEY, []));",
                  "var sharedSaved = rawRead(SHARED_ARTICLES_KEY, []);")
    s = s.replace("if (local.found && Array.isArray(local.value)) own = normalizeArticles(local.value);",
                  "if (local.found && Array.isArray(local.value)) own = local.value.filter(function (item) { return item && !isSharedArticle(item) && (item.ownerAccountId === profile || item.ownerProfile === profile); });")
    s = s.replace("var item = normalizeArticle(raw);", "var item = Object.assign({}, raw);")

    # Names are presentation. Ownership and local storage are always keyed by
    # the immutable Google account ID.
    s = s.replace("var PROFILES = ['David'];", "var PROFILES = [];")
    old_valid = """function valid(name) {
    if (PROFILES.indexOf(name) >= 0) return true;
    var account = M.Account && typeof M.Account.current === 'function' ? M.Account.current() : null;
    return !!(account && account.id === name);
  }"""
    new_valid = """function valid(name) {
    var account = M.Account && typeof M.Account.current === 'function' ? M.Account.current() : null;
    return !!(account && typeof account.id === 'string' && account.id && account.id === name);
  }"""
    if old_valid in s:
        s = s.replace(old_valid, new_valid)
    elif new_valid not in s:
        raise SystemExit("Account identity validator was not found in profiles.js")

    s = s.replace(
        "return !isSharedArticle(item) && ((item && item.ownerProfile === profile) || (item && item.author === profile));",
        "return !isSharedArticle(item) && !!item && (item.ownerAccountId === profile || item.ownerProfile === profile);"
    )
    s = s.replace(
        "var owner = item.ownerProfile || (item.author === 'David' ? 'David' : '');",
        "var owner = item.ownerAccountId || item.ownerProfile || '';"
    )
    s = s.replace(
        "var owner = item.ownerProfile || (item.author === 'David' || item.author === 'Mercy' ? item.author : '');",
        "var owner = item.ownerAccountId || item.ownerProfile || '';"
    )
    write_articles = """function writeArticles(profile, value) {
    if (!Array.isArray(value)) return false;
    var own = [], shared = [], invalidOwner = false;
    value.forEach(function (raw) {
      if (!raw || typeof raw !== 'object') return;
      var item = Object.assign({}, raw);
      if (isSharedArticle(item)) { shared.push(item); return; }
      var owner = item.ownerAccountId || item.ownerProfile || '';
      if (owner !== profile) { invalidOwner = true; return; }
      item.ownerProfile = profile;
      item.ownerAccountId = profile;
      own.push(item);
    });
    if (invalidOwner) return false;
    var previousShared = rawRead(SHARED_ARTICLES_KEY, []);
    var merged = Array.isArray(previousShared) ? previousShared.filter(function (item) {
      return !shared.some(function (next) { return next && item && next.id === item.id; });
    }).concat(shared) : shared;
    return rawWrite(storageKey(profile, 'merdd_articles'), own) && rawWrite(SHARED_ARTICLES_KEY, merged);
  }"""
    s, write_count = re.subn(
        r"(?ms)^  function writeArticles\\(profile,\\s*value\\) \\{.*?^  \\}\\n",
        "  " + write_articles.replace("\\n", "\\n  ") + "\\n",
        s,
        count=1,
    )
    if write_count != 1:
        raise SystemExit("Account-safe article writer was not found")
    s = s.replace("      item.ownerProfile = profile;\n      own.push(item);",
                  "      item.ownerProfile = profile;\n      item.ownerAccountId = profile;\n      own.push(item);")
    s = s.replace("return Object.assign({}, item, {ownerProfile:profile, ownerAccountId:profile});",
                  "return Object.assign({}, item, {ownerProfile:profile, ownerAccountId:profile});")
    s = s.replace("return Object.assign({}, item, {ownerProfile:profile});",
                  "return Object.assign({}, item, {ownerProfile:profile, ownerAccountId:profile});")
    s = s.replace("return Object.assign({}, item, {ownerProfile:profile});",
                  "return Object.assign({}, item, {ownerProfile:profile, ownerAccountId:profile});")
    s = s.replace("return Object.assign({}, item, {ownerProfile:profile});",
                  "return Object.assign({}, item, {ownerProfile:profile, ownerAccountId:profile});")

    # Keep the selected display name API for interface copy; add a separate,
    # stable account-ID accessor for storage, ownership and sync.
    current_line = "current:function () { return ready && valid(active) ? activeDisplayName : ''; },"
    expanded_line = """current:function () { return ready && valid(active) ? activeDisplayName : ''; },
    currentId:function () { return ready && valid(active) ? active : ''; },
    displayName:function () { return ready && valid(active) ? activeDisplayName : ''; },"""
    if current_line in s:
        s = s.replace(current_line, expanded_line, 1)
    elif "currentId:function () { return ready && valid(active) ? active : ''; }," not in s:
        raise SystemExit("Could not add the account-ID accessor to profiles.js")

    # Remove the obsolete chooser and switching action entirely.
    s = re.sub(r"(?ms)^  function renderChooser\(message\) \{.*?^  function notify\(", "  function notify(", s, count=1)
    s = re.sub(r"(?ms)^  function switchProfile\(\) \{.*?^  function clear\(\)", "  function clear()", s, count=1)
    s = re.sub(r"(?ms)^  M\.actions\['profile-select'\] = function \(button\) \{.*?^  M\.Profiles = \{", "  M.Profiles = {", s, count=1)
    s = s.replace("    names:PROFILES.slice(), start:start, switchProfile:switchProfile, clear:clear,",
                  "    start:start, clear:clear,")
    s = re.sub(r",\s*stage:function \(message\) \{ renderChooser\(message \|\| ''\); \}", "", s)
    s = s.replace("  var chooserMessage = '';\n", "")
    s = s.replace("    chooserMessage = '';\n", "")
    s = s.replace("    chooserMessage = 'This browser could not save the selected workspace. Enable site storage and try again.'; renderChooser(chooserMessage); return false;",
                  "    if (M.toast) M.toast('Merdd could not save your account workspace on this device. Check your browser storage settings and try again.'); return false;")
    s = s.replace("    renderChooser(chooserMessage);\n", "    return false;\n")
    s = s.replace("    if (M.Profiles && typeof M.Profiles.switchProfile === 'function') M.Profiles.switchProfile();\n", "")
    s = s.replace("    if (M.Profiles && typeof M.Profiles.stage === 'function') M.Profiles.stage();\n", "")

    # Remove any old name-based fallback from the shared store. A paper's author
    # is a display label, never proof of record ownership.
    if "migrateRetiredStorage();" in s:
        raise SystemExit("Legacy destructive storage migration is still active")
    if "function renderChooser(" in s or "profile-select" in s or "switchProfile" in s:
        raise SystemExit("Legacy profile-selection code remains active")
    if "currentId:function () { return ready && valid(active) ? active : ''; }" not in s:
        raise SystemExit("Stable account-ID accessor was not installed")
    write("modules/profiles.js", s)

def patch_flashcards():
    s = read("modules/flashcards-store.js")
    s = s.replace("var PROFILE_NAMES = ['David'];", "var PROFILE_NAMES = [];")
    s = s.replace("var PROFILE_NAMES = ['David', 'Mercy'];", "var PROFILE_NAMES = [];")
    old_valid = "function validProfile(name) { return PROFILE_NAMES.indexOf(name) >= 0; }"
    new_valid = "function validProfile(name) { return !!name && !!M.Profiles && typeof M.Profiles.currentId === 'function' && name === M.Profiles.currentId(); }"
    s = replace_required(s, old_valid, new_valid, "Flashcard account-scope validator")
    s, count = re.subn(
        r"(?ms)^  function activeProfile\(\) \{.*?^  \}\n",
        "  function activeProfile() { return M.Profiles && typeof M.Profiles.currentId === 'function' ? M.Profiles.currentId() : ''; }\n",
        s,
        count=1,
    )
    if count != 1:
        raise SystemExit("Flashcard active account accessor was not found")
    old_sync = "var match = /^fcv1-(deck|card|review)-(David)-(.+)$/.exec(String(id || ''));\n    return match ? {type:match[1], profile:match[2], entityId:match[3]} : null;"
    new_sync = """var value = String(id || ''), match = /^fcv1-(deck|card|review)-/.exec(value), profile = activeProfile();
    if (!match || !profile) return null;
    var rest = value.slice(match[0].length);
    if (rest.indexOf(profile + '-') !== 0) return null;
    return {type:match[1], profile:profile, entityId:rest.slice(profile.length + 1)};"""
    if old_sync in s:
        s = s.replace(old_sync, new_sync)
    elif "var value = String(id || ''), match = /^fcv1-(deck|card|review)-/.exec(value)" not in s:
        raise SystemExit("Flashcard sync ID parser was not found")
    s = s.replace("profiles:PROFILE_NAMES.slice(),", "profiles:function () { var current = activeProfile(); return current ? [current] : []; },")
    write("modules/flashcards-store.js", s)

def patch_research():
    s = read("modules/research.js")
    s = s.replace(
        "var profile = M.Profiles && M.Profiles.current ? M.Profiles.current() : '';",
        "var profile = M.Profiles && M.Profiles.currentId ? M.Profiles.currentId() : '';"
    )
    s = s.replace("ownerProfile:M.Profiles.current()", "ownerProfile:M.Profiles.currentId(),ownerAccountId:M.Profiles.currentId()")
    s = s.replace(
        "article.ownerProfile !== M.Profiles.current()",
        "article.ownerProfile !== M.Profiles.currentId()"
    )
    s = s.replace("(author !== 'David')", "(author !== M.Profiles.current())")
    s = s.replace("author !== 'David'", "author !== M.Profiles.current()")
    if "ownerProfile:M.Profiles.current()" in s:
        raise SystemExit("Research ownership still uses a display name")
    if "article.ownerProfile !== M.Profiles.current()" in s:
        raise SystemExit("Research ownership validation still uses a display name")
    write("modules/research.js", s)

    s = read("modules/research-publication.js")
    s = s.replace(
        "function validAuthor(author) { return author === 'David'; }",
        "function validAuthor(author) { return typeof author === 'string' && !!M.Profiles && typeof M.Profiles.current === 'function' && author === M.Profiles.current(); }"
    )
    s = s.replace(
        "The author must be David before publishing.",
        "Your signed-in display name is used as the author."
    )
    s = s.replace(
        "The author must be David.",
        "Your signed-in display name is used as the author."
    )
    if "function validAuthor(author) { return author === 'David'; }" in s:
        raise SystemExit("Research publication still restricts authors to David")
    write("modules/research-publication.js", s)

    s = read("modules/research-docs.js")
    s = s.replace(
        "function activeProfile() { return M.Profiles && typeof M.Profiles.current === 'function' ? M.Profiles.current() : ''; }",
        "function activeProfile() { return M.Profiles && typeof M.Profiles.currentId === 'function' ? M.Profiles.currentId() : ''; }"
    )
    s = s.replace(
        "(item.ownerProfile === profile || item.author === profile || item.shared === true || item.shareStatus === 'shared')",
        "(item.ownerAccountId === profile || item.ownerProfile === profile || item.shared === true || item.shareStatus === 'shared')"
    )
    s = s.replace("Select an authenticated workspace before saving research.",
                  "Sign in to your Merdd account before saving research.")
    s = s.replace("Select an authenticated workspace before saving research history.",
                  "Sign in to your Merdd account before saving research history.")
    write("modules/research-docs.js", s)

def patch_account_scopes():
    for rel in [
        "modules/board.js",
        "modules/games.js",
        "modules/periodic-challenges.js",
        "modules/periodic-challenge-interactions.js",
        "modules/practice-center.js",
        "modules/mistake-bank.js",
        "modules/anatomy.js",
        "modules/study.js",
        "modules/sync.js",
    ]:
        s = read(rel)
        s = s.replace("M.Profiles.current()", "M.Profiles.currentId()")
        s = s.replace("M.Profiles && typeof M.Profiles.currentId === 'function' ? M.Profiles.currentId() : 'David'",
                      "M.Profiles && typeof M.Profiles.currentId === 'function' ? M.Profiles.currentId() : ''")
        s = s.replace("M.Profiles && M.Profiles.currentId ? M.Profiles.currentId() : 'David'",
                      "M.Profiles && M.Profiles.currentId ? M.Profiles.currentId() : ''")
        s = s.replace("player !== 'David'", "player !== M.Profiles.currentId()")
        s = s.replace("profileName !== 'David'", "profileName !== M.Profiles.currentId()")
        s = s.replace("['David'].indexOf(player) < 0", "(!player || player !== M.Profiles.currentId())")
        s = s.replace("['David'].indexOf(state.player) >= 0", "state.player === M.Profiles.currentId()")
        s = s.replace("['David'].indexOf(session.player) >= 0", "session.player === M.Profiles.currentId()")
        s = s.replace("['David'].indexOf(player) >= 0", "player === M.Profiles.currentId()")
        s = s.replace("M.Profiles.currentId() : 'David'", "M.Profiles.currentId() : ''")
        if rel == "modules/games.js":
            s = s.replace("M.escape(M.Profiles.currentId())", "M.escape(M.Profiles.current())")
            s = s.replace("Choose an authenticated workspace first.",
                          "Sign in to your Merdd account before starting a round.")
        if rel == "modules/practice-center.js":
            s = s.replace(
                "Learner: <strong>' + esc(player) + '</strong>",
                "Signed in as <strong>' + esc(M.Profiles.current()) + '</strong>"
            )
            s = s.replace(
                "The bundled question banks are loading for offline use. No account or timer is required.",
                "The practice questions are loading for offline use."
            )
            s = s.replace(
                "Free and accountless. Answers and progress stay on this device in local storage; nothing is synced or submitted as an exam score.",
                "Your answers and practice progress are saved on this device under your Merdd account. They are not submitted as an official exam score."
            )
            s = s.replace("Choose an authenticated workspace first.",
                          "Sign in to your Merdd account before starting practice.")
        if rel == "modules/anatomy.js":
            s = s.replace(" : 'David');", " : '');")
            s = s.replace("JAMB Biology focus", "Study focus")
            s = s.replace("JAMB focus:", "Study focus:")
            s = s.replace("['Biology','Anatomy Lab','JAMB']", "['Biology','Anatomy Lab']")
            s = s.replace("JAMB section", "exam-specific section")
        write(rel, s)

    s = read("modules/reminders.js")
    s = s.replace("function selectedPlayer() { return 'David'; }",
                  "function selectedPlayer() { return M.Profiles && M.Profiles.currentId ? M.Profiles.currentId() : ''; }")
    write("modules/reminders.js", s)

def remove_quest_surfaces():
    index = read("index.html")
    for asset in [
        '<link rel="stylesheet" href="./question-bank.css">\n',
        '  <script defer src="./modules/quiz.js"></script>\n',
        '  <script defer src="./modules/question-bank.js"></script>\n',
        '  <script defer src="./modules/exam-board-practice.js"></script>\n',
    ]:
        index = index.replace(asset, "")
    index = re.sub(r'<button[^>]*data-view="quiz"[^>]*>.*?</button>', "", index, flags=re.S)
    index = index.replace('<button type="button" data-view="about">The Lab Duo</button>',
                          '<button type="button" data-view="about">About Merdd</button>')
    index = index.replace("Merdd — an independent STEM learning platform created by David.",
                          "Merdd is your STEM learning workspace for research, study and scientific exploration.")
    write("index.html", index)

    app = read("app.js")
    app = re.sub(r"(?m)^\s*M\.safeLoadJson\('./data/exam-practice\.json'.*?\);\s*\n", "", app)
    app = re.sub(r"(?ms)^\s*M\.actions\['profile-switch'\] = function \(\) \{.*?^\s*\};\s*\n", "", app)
    write("app.js", app)

    home = read("modules/home.js")
    home = re.sub(r"'<button class=\"feature-card card\" type=\"button\" data-view=\"quiz\">.*?</button>'\s*\+",
                  "", home, flags=re.S)
    home = re.sub(r"'<button class=\"feature-card card qb-entry-card\"[^>]*data-action=\"question-manager-open\".*?</button>'\s*\+",
                  "", home, flags=re.S)
    home = home.replace(
        "'DAVID &amp; MERCY · STEM WORKSPACE'",
        "'YOUR PERSONAL WORKSPACE'"
    )
    home = home.replace(
        "Notes and learning records are saved on this device.",
        "Your research syncs with your Merdd account. Work in other tools stays on this device."
    )
    home = home.replace(
        "Research archive",
        "Research workspace"
    ).replace(
        "Save and search cited notes on this device.",
        "Write papers, manage sources and revisit your published research."
    )
    home = home.replace(
        '<button class="feature-card card" type="button" data-view="maps">',
        '<button class="feature-card card" type="button" data-view="practice"><span class="feature-icon">▣</span><strong>STEM Practice</strong><span class="small-note">Work through reviewed questions with explanations and sources.</span></button>\' +\n      \'<button class="feature-card card" type="button" data-view="maps">'
    )
    home = home.replace(
        "emry searches notes saved on this device and public citation records. It returns sources, not generated answers.",
        "Emry searches Merdd’s published research and returns the sources behind each result."
    )
    home = home.replace("DAVID · STEM WORKSPACE", "YOUR PERSONAL WORKSPACE")
    write("modules/home.js", home)

    errors = read("modules/error-boundaries.js")
    errors = errors.replace("    quiz: 'JAMB CBT and exam practice', ", "    ")
    errors = errors.replace("    'exam-board-practice': 'Exam-board practice', ", "    ")
    errors = errors.replace("    'question-manager': 'Question Bank Manager', ", "    ")
    errors = errors.replace("about: 'The Lab Duo'", "about: 'About Merdd'")
    errors = errors.replace("Component reset needed. Click here to reload this module.",
                            "This section needs to reload. Your other sections are still available.")
    errors = errors.replace("That action could not be completed. Your other Merdd modules remain available.",
                            "That didn’t work. Your other Merdd sections are still available.")
    write("modules/error-boundaries.js", errors)

    sw = read("sw.js")
    for item in [
        "./question-bank.css",
        "./modules/quiz.js",
        "./modules/question-bank.js",
        "./modules/exam-board-practice.js",
        "./data/exam-practice.json",
        "./data/merdd-quest-seed.json",
    ]:
        sw = sw.replace("'" + item + "', ", "").replace("'" + item + "',", "")
        sw = sw.replace('"' + item + '", ', "").replace('"' + item + '",', "")
    sw = re.sub(r"merdd-lab-shell-v[0-9]+", "merdd-lab-shell-v67", sw)
    write("sw.js", sw)

    # Remove these routes from the built application, but leave their source
    # records in the release archive so the content is not destroyed.
    for rel in [
        "modules/quiz.js",
        "modules/question-bank.js",
        "modules/exam-board-practice.js",
        "question-bank.css",
        "data/exam-practice.json",
        "data/merdd-quest-seed.json",
    ]:
        path = root / rel
        if path.exists():
            path.unlink()

def patch_copy():
    access = read("modules/access.js")
    access = access.replace(
        "Enter the shared security passcode to unlock this workspace. No individual account is required.",
        "Enter the shared access passcode. You’ll then sign in with your Google account."
    )
    access = access.replace("Access service unavailable. The workspace remains locked.",
                            "Merdd couldn’t verify your access code. The app remains locked.")
    write("modules/access.js", access)

    flashcards = read("modules/flashcards.js")
    flashcards = flashcards.replace(
        "The card change was not saved; the existing profile remains unchanged.",
        "The card change was not saved. Your existing flashcards remain unchanged."
    )
    flashcards = flashcards.replace(
        "The daily goal was not saved. Your previously saved profile remains unchanged.",
        "The daily goal was not saved. Your previous settings remain unchanged."
    )
    flashcards = flashcards.replace(
        "Profile replaced from a validated JSON backup.",
        "Your flashcard collection was restored from the validated backup."
    )
    write("modules/flashcards.js", flashcards)

    docs = read("modules/research-docs.js")
    docs = docs.replace("Select an authenticated workspace before saving research.",
                        "Sign in to your Merdd account before saving research.")
    docs = docs.replace("Select an authenticated workspace before saving research history.",
                        "Sign in to your Merdd account before saving research history.")
    write("modules/research-docs.js", docs)

def main():
    patch_profiles()
    patch_flashcards()
    patch_research()
    patch_account_scopes()
    remove_quest_surfaces()
    patch_copy()

    # Fail closed if obsolete destinations or fixed-name author restrictions remain.
    for rel in ["index.html", "app.js", "modules/home.js", "modules/research.js",
                "modules/research-publication.js", "modules/profiles.js", "sw.js"]:
        source = read(rel)
        if re.search(r"Merdd Quest|MERDD QUEST|data-view=\"quiz\"|profile-switch|profile-select", source, re.I):
            raise SystemExit("Obsolete Quest/profile-selection UI remains in " + rel)
    if "function validAuthor(author) { return author === 'David'; }" in read("modules/research-publication.js"):
        raise SystemExit("Fixed-name research author validation remains")
    if "M.Profiles.current()" in read("modules/flashcards-store.js"):
        raise SystemExit("Flashcards still use a display name as the storage key")
    print("Account personalization, account-scoped storage, non-destructive legacy handling, and Quest removal applied.")

if __name__ == "__main__":
    main()
