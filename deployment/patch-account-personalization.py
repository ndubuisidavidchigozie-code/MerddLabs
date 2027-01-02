#!/usr/bin/env python3
from pathlib import Path
import json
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
        r"(?ms)^  function writeArticles\(profile,\s*value\) \{.*?^  \}\n",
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
        if rel == "modules/anatomy.js":
            s = s.replace(" : 'David');", " : '');")
            s = s.replace("JAMB Biology focus", "Study focus")
            s = s.replace("JAMB focus:", "Study focus:")
            s = s.replace("['Biology','Anatomy Lab','JAMB']", "['Biology','Anatomy Lab']")
            s = s.replace("JAMB section", "study section")
            s = s.replace("JAMB sections describe useful topic patterns, not verified past-question claims.",
                          "Study notes highlight useful topic patterns and are not presented as past-exam questions.")
            s = s.replace("anatomy-jamb", "anatomy-study")
        write(rel, s)

    s = read("modules/reminders.js")
    s = s.replace("function selectedPlayer() { return 'David'; }",
                  "function selectedPlayer() { return M.Profiles && M.Profiles.currentId ? M.Profiles.currentId() : ''; }")
    write("modules/reminders.js", s)

def remove_quest_surfaces():
    index = read("index.html")
    for asset in [
        '<link rel="stylesheet" href="./question-bank.css">\n',
        '<link rel="stylesheet" href="./practice.css">\n',
        '<link rel="stylesheet" href="./mistake-bank.css">\n',
        '  <script defer src="./modules/quiz.js"></script>\n',
        '  <script defer src="./modules/question-bank.js"></script>\n',
        '  <script defer src="./modules/exam-board-practice.js"></script>\n',
        '  <script defer src="./modules/practice-center.js"></script>\n',
        '  <script defer src="./modules/mistake-bank.js"></script>\n',
        '  <script defer src="./modules/periodic-challenges.js"></script>\n',
        '  <script defer src="./modules/periodic-challenge-interactions.js"></script>\n',
        '<link rel="stylesheet" href="./periodic-challenges.css">\n',

    ]:
        index = index.replace(asset, "")
    index = re.sub(r'<button[^>]*data-view="(?:quiz|practice|mistake-bank)"[^>]*>.*?</button>', "", index, flags=re.S)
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
    home = re.sub(r"'<button[^>]*data-view=\"(?:quiz|practice|mistake-bank)\"[^>]*>.*?</button>'\s*\+", "", home, flags=re.S)
    home = re.sub(r"'<button class=\"feature-card card qb-entry-card\"[^>]*data-action=\"question-manager-open\".*?</button>'\s*\+", "", home, flags=re.S)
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
        "emry searches notes saved on this device and public citation records. It returns sources, not generated answers.",
        "Emry searches Merdd’s published research and returns the sources behind each result."
    )
    home = home.replace("DAVID · STEM WORKSPACE", "YOUR PERSONAL WORKSPACE")
    write("modules/home.js", home)

    # Final sweep: no retired question destinations may remain in any shipped
    # HTML fragment, including markup generated by JavaScript template strings.
    for source_path in list(root.rglob("*.js")) + list(root.rglob("*.html")):
        source = source_path.read_text(encoding="utf-8")
        cleaned = re.sub(
            r"<button\b[^>]*data-view=[\"'](?:quiz|practice|mistake-bank)[\"'][^>]*>.*?</button>",
            "",
            source,
            flags=re.S | re.I,
        )
        if cleaned != source:
            source_path.write_text(cleaned, encoding="utf-8")

    errors = read("modules/error-boundaries.js")
    errors = errors.replace("    quiz: 'JAMB CBT and exam practice', ", "    ")
    errors = errors.replace("    'exam-board-practice': 'Exam-board practice', ", "    ")
    errors = errors.replace("    'question-manager': 'Question Bank Manager', ", " ")
    errors = errors.replace("    'practice': 'STEM Practice Centre', ", " ")
    errors = errors.replace("    'mistake-bank': 'Mistake Bank', ", " ")
    errors = re.sub(r"(?m)^\s*['\"]?(?:quiz|exam-board-practice|question-manager|practice|mistake-bank)['\"]?\s*:\s*['\"][^'\"]*['\"],?\s*\n", "", errors, flags=re.I)
    # Drop any leftover retired route labels from the error-boundary registry.
    errors = re.sub(r"(?im)^[^\n]*(?:quiz|exam-board-practice|question-manager|practice|mistake-bank)[^\n]*\n", "", errors)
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
        "./modules/practice-center.js",
        "./modules/mistake-bank.js",
        "./modules/periodic-challenges.js",
        "./modules/periodic-challenge-interactions.js",
        "./periodic-challenges.css",

        "./practice.css",
        "./mistake-bank.css",
        "./data/exam-practice.json",
        "./data/merdd-quest-seed.json",
        "./data/practice-questions.json",
        "./data/nigeria-atlas-practice.json",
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
    ]:
        path = root / rel
        if path.exists():
            path.unlink()

def remove_atlas_quiz():
    maps = read("modules/maps.js")

    for line in [
        "  var zoneNames = ['North Central', 'North East', 'North West', 'South East', 'South South', 'South West'];\n",
        "  var HISTORY_KEY = 'merdd_atlas_quiz_v1';\n",
        "  var QUIZ_SECONDS = 90;\n",
        "  var QUIZ_QUESTIONS = 5;\n",
        "  var timerHandle = null;\n",
        "  M.atlasQuiz = M.atlasQuiz || {active:false, completed:false};\n",
        "  M.nigeriaAtlasPractice = M.nigeriaAtlasPractice || null;\n",
    ]:
        if line not in maps:
            raise SystemExit("Atlas question removal anchor missing: " + line.strip())
        maps = maps.replace(line, "", 1)

    maps, count = re.subn(
        r"(?m)^\s*\{name:'Original Atlas evidence practice'.*?\},\n",
        "",
        maps,
    )
    if count != 1:
        raise SystemExit("Atlas practice source-register entry was not removed exactly once")

    def remove_function(source, name):
        pattern = r"(?ms)^  function " + re.escape(name) + r"\([^\n]*\) \{.*?^  \}\n"
        result, removed = re.subn(pattern, "", source, count=1)
        if removed != 1:
            raise SystemExit("Could not remove retired Atlas function: " + name)
        return result

    for name in [
        "quizHistory", "quizHistorySummary", "currentQuizQuestion", "quizChoices",
        "renderQuiz", "allStates", "shuffle", "makeQuestion", "makeAtlasPracticeQuestion",
        "startQuiz", "resumeQuiz", "answerQuiz", "nextQuizQuestion", "stopQuiz",
        "finishQuiz", "renderQuizIntoPage", "selectFromMap",
    ]:
        maps = remove_function(maps, name)

    maps = maps.replace(
        " + (M.atlasQuiz && M.atlasQuiz.active && M.atlasQuiz.mode === 'map' ? '<p class=\"atlas-map-hint\" role=\"status\">Map challenge is active: tap a state boundary to answer.</p>' : '')",
        "",
    )
    maps = maps.replace(
        "    if (M.atlasQuiz && M.atlasQuiz.active && M.atlasQuiz.mode === 'map') answerQuiz(name);\n",
        "",
    )
    maps = maps.replace(
        "        if (M.atlasQuiz && M.atlasQuiz.active && M.atlasQuiz.mode === 'map' && stateFeature) {\n"
        "          if (stateFeature.properties.shapeName) selectFromMap(stateFeature.properties.shapeName);\n"
        "          return;\n"
        "        }\n",
        "",
    )
    maps = maps.replace(
        "selectFromMap(stateFeature.properties.shapeName)",
        "setSelectedState(stateFeature.properties.shapeName)",
    )
    maps = re.sub(r"(?m)^  actions\['atlas-quiz-[^\n]+\n", "", maps)
    maps = maps.replace("      renderQuiz() +\n", "")

    old_wrapper = (
        "  M.views.maps = function () {\n"
        "    var html = atlasBaseMapsView(), quizMarkup = renderQuiz();\n"
        "    html = html.replace(quizMarkup, quizMarkup + renderHistory());\n"
        "    return html.replace('</aside></div>', mineralFilterPanel() + '</aside></div>');\n"
        "  };\n"
    )
    new_wrapper = (
        "  M.views.maps = function () {\n"
        "    var html = atlasBaseMapsView();\n"
        "    html = html.replace('<div class=\"atlas-lower-grid\">', renderHistory() + '<div class=\"atlas-lower-grid\">');\n"
        "    return html.replace('</aside></div>', mineralFilterPanel() + '</aside></div>');\n"
        "  };\n"
    )
    if old_wrapper not in maps:
        raise SystemExit("Atlas map wrapper anchor missing")
    maps = maps.replace(old_wrapper, new_wrapper, 1)

    maps = maps.replace("    renderQuizIntoPage();\n", "")
    maps = maps.replace("        if (successKey === 'nigeriaAtlasPractice') renderQuizIntoPage();\n", "")
    maps = maps.replace("    clearInterval(timerHandle); timerHandle = null;\n", "")
    maps = maps.replace(
        "    if (M.atlasQuiz && M.atlasQuiz.active) { M.atlasQuiz.active=false; M.atlasQuiz.paused=true; }\n",
        "",
    )
    maps = maps.replace(
        "    M.atlasQuiz = {active:false,completed:false,paused:false,stopped:false};\n",
        "",
    )
    maps = re.sub(
        r"(?m)^  loadData\('./data/nigeria-atlas-practice\.json'.*\n",
        "",
        maps,
    )

    if re.search(r"quiz|question|nigeriaAtlasPractice|atlasQuiz|challenge|practice", maps, re.I):
        remaining = [
            f"{index + 1}: {line.strip()}"
            for index, line in enumerate(maps.splitlines())
            if re.search(r"quiz|question|nigeriaAtlasPractice|atlasQuiz|challenge|practice", line, re.I)
        ]
        raise SystemExit("Question-based Atlas code remains in modules/maps.js: " + " || ".join(remaining[:12]))
    write("modules/maps.js", maps)

    css = read("maps.css")
    css = "".join(
        line for line in css.splitlines(keepends=True)
        if not re.search(r"\.atlas-(?:map-hint|quiz|performance)", line)
    )
    write("maps.css", css)

    practice_data = root / "data/nigeria-atlas-practice.json"
    if practice_data.exists():
        practice_data.unlink()

    sw = read("sw.js")
    sw = sw.replace("'./data/nigeria-atlas-practice.json', ", "")
    sw = sw.replace('"./data/nigeria-atlas-practice.json", ', "")
    if "nigeria-atlas-practice.json" in sw:
        raise SystemExit("Retired Atlas question dataset remains in service-worker precache")
    write("sw.js", sw)


def remove_periodic_quizzes():
    source = read("modules/games.js")

    def remove_function(text, name):
        pattern = r"(?ms)^  function " + re.escape(name) + r"\([^\n]*\) \{.*?^  \}\n"
        result, count = re.subn(pattern, "", text, count=1)
        if count != 1:
            raise SystemExit("Could not remove retired periodic game function: " + name)
        return result

    def remove_assignment(text, namespace, name):
        token = "  " + namespace + "['" + name + "'] = function"
        start = text.find(token)
        if start < 0:
            raise SystemExit("Missing retired periodic game handler: " + name)
        line_end = text.find("\n", start)
        first_line = text[start:line_end]
        if "};" in first_line:
            return text[:start] + text[line_end + 1:]
        end = text.find("\n  };", start)
        if end < 0:
            raise SystemExit("Could not find end of retired periodic game handler: " + name)
        return text[:start] + text[end + len("\n  };\n"):]

    for name in [
        "poolFor", "valueFor", "promptFor", "makeQuestion", "scoreId",
        "recordScore", "combinedScores", "periodicView", "formulaStartView",
        "formulaView", "createFormulaRound",
    ]:
        source = remove_function(source, name)

    for name in [
        "open-periodic", "open-formula", "play-back", "periodic-answer",
        "periodic-next", "periodic-again", "formula-restart", "formula-card",
    ]:
        source = remove_assignment(source, "actions", name)
    for name in ["periodic-start", "formula-start"]:
        source = remove_assignment(source, "submits", name)

    source, count = re.subn(
        r"(?ms)^  M\.views\.playStart = function \(\) \{.*?^  \};\n",
        "",
        source,
    )
    if count < 1:
        raise SystemExit("Could not remove the retired Play landing view")

    source, count = re.subn(
        r"(?ms)^  M\.views\.play = function \(\) \{.*?^  \};\n",
        "  M.views.play = periodicExplorerView;\n",
        source,
        count=1,
    )
    if count != 1:
        raise SystemExit("Could not replace the Play view with the periodic-table reference explorer")

    source, count = re.subn(
        r"(?ms)^  var basePlay = M\.views\.play;\n  M\.views\.play = function \(\) \{.*?^  \};\n",
        "",
        source,
        count=1,
    )
    if count != 1:
        raise SystemExit("Could not remove the legacy Play-view wrapper")

    source = source.replace("  M.gameMode = '';\n  M.periodicGame = null;\n  M.formulaGame = null;\n", "")
    source = source.replace("    M.gameMode = 'periodic';\n    M.periodicGame = null;\n", "")
    source = source.replace("    M.gameMode = 'formula';\n    M.formulaGame = null;\n", "")
    source = source.replace(
        "  actions['periodic-explorer-back'] = function () { periodicExplorer = false; M.gameMode = ''; elementSearchQuery = ''; elementFilters = { category: '', block: '', group: '', period: '' }; M.navigate('play'); };",
        "  actions['periodic-explorer-back'] = function () { periodicExplorer = false; elementSearchQuery = ''; elementFilters = { category: '', block: '', group: '', period: '' }; M.navigate('tools'); };",
    )
    source = source.replace(
        "  if (M.Profiles && typeof M.Profiles.onChange === 'function') M.Profiles.onChange(function () {\n    M.gameMode = ''; M.periodicGame = null; M.formulaGame = null; periodicExplorer = false;",
        "  if (M.Profiles && typeof M.Profiles.onChange === 'function') M.Profiles.onChange(function () {\n    periodicExplorer = false;",
    )
    source = source.replace("Back to Play", "Back to Tools")

    retired = [
        "M.periodicGame", "M.formulaGame", "M.gameMode", "periodic-start",
        "periodic-answer", "periodic-next", "periodic-again",
        "actions['open-periodic']", "actions['open-formula']", "formula-start",
        "formula-card", "formula-restart", "play-back", "Periodic Table Quiz",
        "Formula Match", "Untimed questions", "question type",
    ]
    for token in retired:
        if token in source:
            raise SystemExit("Retired periodic game code remains in modules/games.js: " + token)
    write("modules/games.js", source)

    index = read("index.html")
    index = re.sub(
        r'<section class="feature-menu-group"><h3>Learning and practice</h3>.*?</section>',
        "",
        index,
        flags=re.S | re.I,
    )
    index = index.replace(
        '<button type="button" data-view="play" aria-pressed="false"><span class="nav-icon">◇</span><span>Play</span></button>',
        '<button type="button" data-action="open-periodic-explorer" aria-pressed="false"><span class="nav-icon">◇</span><span>Periodic Table</span></button>',
    )
    write("index.html", index)

    home = read("modules/home.js")
    home = home.replace(
        '<button class="btn-primary" type="button" data-view="play">Open Play</button>',
        '<button class="btn-primary" type="button" data-action="open-periodic-explorer">Explore Periodic Table</button>',
    )
    write("modules/home.js", home)


def remove_anatomy_quiz():
    source = read("modules/anatomy.js")

    def remove_function(text, name):
        one_line = r"(?m)^  function " + re.escape(name) + r"\([^\n]*\)\s*\{[^\n]*\}\n"
        result, count = re.subn(one_line, "", text, count=1)
        if count == 1:
            return result
        multi_line = r"(?ms)^  function " + re.escape(name) + r"\([^\n]*\)\s*\{.*?^  \}\n"
        result, count = re.subn(multi_line, "", text, count=1)
        if count != 1:
            raise SystemExit("Could not remove Anatomy quiz function: " + name)
        return result

    source = source.replace("quiz:null,stats:null,", "")
    for name in [
        "profileName", "statsKey", "blankStats", "readStats",
        "quizStatsMarkup", "quizMarkup", "randomize", "startQuestion", "answerQuestion",
    ]:
        source = remove_function(source, name)

    source = source.replace(
        "          jambRelevance:(base.jambRelevance || []).slice(), facts:(base.facts || []).slice(), pronunciation:base.pronunciation || {},\n",
        "          facts:(base.facts || []).slice(), pronunciation:base.pronunciation || {},\n",
    )
    source = source.replace(
        "          relatedStructures:related, quizFunction:base.quizFunction || (base.functions || [])[0] || '',\n",
        "          relatedStructures:related,\n",
    )
    source = re.sub(
        r"(?m)^\s*'<section class=\"anatomy-info-section anatomy-(?:jamb|study)\".*\n",
        "",
        source,
    )
    source = source.replace(
        "Biology explanations are concise, original summaries aligned with standard anatomy and physiology teaching. JAMB sections describe useful topic patterns, not verified past-question claims.",
        "Biology explanations are concise, original summaries aligned with standard anatomy and physiology teaching. The catalog is a visual reference for anatomy and physiology.",
    )
    source = source.replace(
        "Biology explanations are concise, original summaries aligned with standard anatomy and physiology teaching. study sections describe useful topic patterns, not verified past-question claims.",
        "Biology explanations are concise, original summaries aligned with standard anatomy and physiology teaching. The catalog is a visual reference for anatomy and physiology.",
    )
    source = source.replace(" + quizMarkup() + ", " + ")
    source = source.replace("    state.quiz = null;\n", "")
    source = source.replace(";state.quiz=null;rerender();", ";rerender();")
    source = re.sub(r"(?m)^  actions\['anatomy-quiz-[^\n]*\n", "", source)
    source = re.sub(
        r"(?m)^  if \(M\.Profiles && typeof M\.Profiles\.onChange === 'function'\) M\.Profiles\.onChange\(function\(\)\{state\.stats=readStats\(\);state\.quiz=null;\}\);\n",
        "",
        source,
    )
    source = source.replace("  state.stats=readStats();\n", "")
    source = source.replace(" + '\\n\\nJAMB focus: ' + item.jambRelevance[0]", "")
    source = source.replace(" + '\\n\\nStudy focus: ' + item.jambRelevance[0]", "")

    if re.search(r"quiz|question|jambRelevance|quizFunction|anatomy-jamb", source, re.I):
        remaining = [
            f"{index + 1}: {line.strip()}"
            for index, line in enumerate(source.splitlines())
            if re.search(r"quiz|question|jambRelevance|quizFunction|anatomy-jamb", line, re.I)
        ]
        raise SystemExit("Anatomy knowledge-check code remains: " + " || ".join(remaining[:10]))
    write("modules/anatomy.js", source)

    data_path = root / "data/anatomy-structures.json"
    anatomy_data = json.loads(data_path.read_text(encoding="utf-8"))

    def strip_quiz_fields(value):
        if isinstance(value, dict):
            value.pop("quizFunction", None)
            value.pop("jambRelevance", None)
            for child in value.values():
                strip_quiz_fields(child)
        elif isinstance(value, list):
            for child in value:
                strip_quiz_fields(child)

    strip_quiz_fields(anatomy_data)
    data_path.write_text(json.dumps(anatomy_data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    css = read("anatomy.css")
    css = css.replace(
        ".anatomy-visual-card, .anatomy-detail-card, .anatomy-quiz",
        ".anatomy-visual-card, .anatomy-detail-card",
    )
    css = "".join(
        line for line in css.splitlines(keepends=True)
        if not re.search(r"\.anatomy-(?:quiz|answer|question|jamb|study)", line)
    )
    write("anatomy.css", css)


def remove_science_practice():
    source = read("modules/science-ui.js")
    source = source.replace(
        "  var E = M.science, STORAGE_KEY = 'merdd_science_practice_v1';",
        "  var E = M.science;",
    )
    source = source.replace(
        ",practiceOpen:false,practiceTool:'force',difficulty:'medium',question:null,practiceAnswer:'',practiceFeedback:'',showSolution:false",
        "",
    )
    source = re.sub(r"(?m)^  var progress = .*?\n", "", source)

    def remove_function(text, name):
        one_line = r"(?m)^  function " + re.escape(name) + r"\([^\n]*\)\s*\{[^\n]*\}\n"
        result, count = re.subn(one_line, "", text, count=1)
        if count == 1:
            return result
        multi_line = r"(?ms)^  function " + re.escape(name) + r"\([^\n]*\)\s*\{.*?^  \}\n"
        result, count = re.subn(multi_line, "", text, count=1)
        if count != 1:
            raise SystemExit("Could not remove Science practice function: " + name)
        return result

    for name in ["solutionPreview", "practiceMarkup", "storeProgress"]:
        source = remove_function(source, name)

    source = source.replace("+practiceMarkup()+", "+")
    source = source.replace(
        "searchable references and optional practice — built to show how each answer is obtained.",
        "searchable references, with worked solutions that show how each result is obtained.",
    )
    source = re.sub(
        r"(?m)^  (?:actions|changes|inputs|submits)\['science-practice-[^\n]*\n",
        "",
        source,
    )
    source = re.sub(r"(?m)^  changes\['science-difficulty'\][^\n]*\n", "", source)

    if re.search(r"practice|question|quiz|mistake", source, re.I):
        remaining = [
            f"{index + 1}: {line.strip()}"
            for index, line in enumerate(source.splitlines())
            if re.search(r"practice|question|quiz|mistake", line, re.I)
        ]
        raise SystemExit("Science question/practice code remains: " + " || ".join(remaining[:10]))
    write("modules/science-ui.js", source)

    engine = read("modules/science-engine.js")
    engine = re.sub(r"(?m)^  var PRACTICE_IDS=.*\n", "", engine)
    engine = remove_function(engine, "solvePracticeQuestion")
    engine = engine.replace(
        "formulaReference:REF_FORMULAS, referenceCategories:SUBJECT_CATEGORIES, practiceToolIds:PRACTICE_IDS,",
        "formulaReference:REF_FORMULAS, referenceCategories:SUBJECT_CATEGORIES,",
    )
    engine = engine.replace("    generatePractice:solvePracticeQuestion,\n", "")
    if re.search(r"practice|question|quiz", engine, re.I):
        raise SystemExit("Science question generator remains in modules/science-engine.js")
    write("modules/science-engine.js", engine)

    css = read("scientific-tools.css")
    css = "".join(
        line for line in css.splitlines(keepends=True)
        if not re.search(r"\.science-(?:practice|question|mistakes)", line)
    )
    write("scientific-tools.css", css)


def remove_simulation_practice():
    def remove_function(source, name):
        one_line = r"(?m)^  function " + re.escape(name) + r"\([^\n]*\)\s*\{[^\n]*\}\n"
        result, count = re.subn(one_line, "", source, count=1)
        if count == 1:
            return result
        multi_line = r"(?ms)^  function " + re.escape(name) + r"\([^\n]*\)\s*\{.*?^  \}\n"
        result, count = re.subn(multi_line, "", source, count=1)
        if count != 1:
            raise SystemExit("Could not remove simulation practice function: " + name)
        return result

    def remove_assignment(source, namespace, name):
        token = "  M." + namespace + "['" + name + "'] = function"
        start = source.find(token)
        if start < 0:
            raise SystemExit("Missing retired simulation handler: " + name)
        line_end = source.find("\n", start)
        first_line = source[start:line_end]
        if "};" in first_line:
            return source[:start] + source[line_end + 1:]
        end = source.find("\n  };", start)
        if end < 0:
            raise SystemExit("Could not find end of retired simulation handler: " + name)
        return source[:start] + source[end + len("\n  };\n"):]

    projectile = read("modules/projectile-lab.js")
    projectile = projectile.replace(
        "lab.drag = !!lab.drag; lab.mode = lab.mode || 'explore';",
        "lab.drag = !!lab.drag; lab.mode = lab.mode === 'guided' ? 'guided' : 'explore';",
    )
    projectile = projectile.replace(
        "  lab.challengeIndex = Number.isInteger(lab.challengeIndex) ? lab.challengeIndex : 0; lab.challengeChoice = lab.challengeChoice === undefined ? '' : lab.challengeChoice; lab.challengeFeedback = lab.challengeFeedback || null;\n",
        "",
    )
    projectile = projectile.replace(
        "  lab.practiceIndex = Number.isInteger(lab.practiceIndex) ? lab.practiceIndex : 0; lab.practiceChoice = lab.practiceChoice === undefined ? '' : lab.practiceChoice; lab.practiceFeedback = lab.practiceFeedback || null; lab.practiceOpen = !!lab.practiceOpen;\n",
        "",
    )
    for name in ["renderChallenge", "renderPractice"]:
        projectile = remove_function(projectile, name)
    projectile = projectile.replace(" + modeButton('challenge', 'Challenges')", "")
    projectile = projectile.replace(" + renderGuided() + renderChallenge() +", " + renderGuided() +")
    projectile = projectile.replace("renderRuns() + renderTheory() + renderPractice() +", "renderRuns() + renderTheory() +")
    projectile = projectile.replace(
        "  M.actions['projectile-mode'] = function (target) { stop(); lab.mode = target.getAttribute('data-mode') || 'explore'; lab.challengeChoice = ''; lab.challengeFeedback = null; lab.practiceChoice = ''; lab.practiceFeedback = null; M.navigate('simulations', true); };",
        "  M.actions['projectile-mode'] = function (target) { stop(); lab.mode = target.getAttribute('data-mode') === 'guided' ? 'guided' : 'explore'; M.navigate('simulations', true); };",
    )
    for name in [
        "projectile-submit-challenge", "projectile-next-challenge",
        "projectile-challenge-choice", "projectile-submit-practice",
        "projectile-next-practice", "projectile-practice-choice",
    ]:
        namespace = "changeActions" if name.endswith("choice") else "actions"
        projectile = remove_assignment(projectile, namespace, name)
    projectile = projectile.replace(
        "  document.addEventListener('toggle', function (event) { syncDragControls(); if (event.target && event.target.matches && event.target.matches('.pm-practice')) lab.practiceOpen = event.target.open; }, true);",
        "  document.addEventListener('toggle', function () { syncDragControls(); }, true);",
    )
    if re.search(r"challenge|practice|quiz", projectile, re.I):
        raise SystemExit("Projectile challenge/practice UI remains in Merdd 1.0")
    write("modules/projectile-lab.js", projectile)

    projectile_content = read("modules/projectile-content.js")
    projectile_content, count = re.subn(
        r"(?ms)^  var practice = \[.*?^  \];\n",
        "",
        projectile_content,
    )
    if count != 1:
        raise SystemExit("Projectile practice question data was not removed exactly once")
    projectile_content = remove_function(projectile_content, "challengeAt")
    projectile_content = projectile_content.replace(
        "return { experiments: experiments, theory: theory, practice: practice, challengeAt: challengeAt };",
        "return { experiments: experiments, theory: theory };",
    )
    write("modules/projectile-content.js", projectile_content)

    pendulum = read("modules/pendulum-lab.js")
    pendulum = pendulum.replace(
        "  lab.mode = lab.mode || 'explore';",
        "  lab.mode = lab.mode === 'guided' ? 'guided' : 'explore';",
    )
    for field in [
        "challengeIndex", "challengeChoice", "challengeFeedback",
        "practiceIndex", "practiceChoice", "practiceFeedback",
    ]:
        pendulum = re.sub(r"(?m)^  lab\." + field + r" = .*?\n", "", pendulum)
    for name in ["renderChallenge", "renderPractice"]:
        pendulum = remove_function(pendulum, name)
    pendulum = pendulum.replace(" + modeButton('challenge', 'Challenges')", "")
    pendulum = pendulum.replace("renderGuided() + renderChallenge() +", "renderGuided() +")
    pendulum = re.sub(
        r"(?m)^\s*'<details class=\"card card-pad pl-practice-details\".*\n",
        "",
        pendulum,
    )
    pendulum, count = re.subn(
        r"(?ms)^  M\.actions\['pendulum-mode'\] = function \(target\) \{.*?^  \};\n",
        "  M.actions['pendulum-mode'] = function (target) { stop(); lab.mode = target.getAttribute('data-mode') === 'guided' ? 'guided' : 'explore'; M.navigate('simulations', true); };\n",
        pendulum,
        count=1,
    )
    if count != 1:
        raise SystemExit("Pendulum mode handler could not be simplified")
    for name in [
        "pendulum-submit-challenge", "pendulum-next-challenge",
        "pendulum-challenge-choice", "pendulum-submit-practice",
        "pendulum-next-practice", "pendulum-practice-choice",
    ]:
        namespace = "changeActions" if name.endswith("choice") else "actions"
        pendulum = remove_assignment(pendulum, namespace, name)
    pendulum = re.sub(
        r"(?m)^\s*lab\.(?:challengeFeedback|challengeChoice|practiceFeedback|practiceChoice)\s*=.*\n",
        "",
        pendulum,
    )
    if re.search(r"challenge|practice|quiz", pendulum, re.I):
        raise SystemExit("Pendulum challenge/practice UI remains in Merdd 1.0")
    write("modules/pendulum-lab.js", pendulum)

    pendulum_content = read("modules/pendulum-content.js")
    for prop in ["challenges", "practice"]:
        pattern = r"(?ms)^    " + prop + r": \[.*?^    \],\n"
        pendulum_content, count = re.subn(pattern, "", pendulum_content, count=1)
        if count != 1:
            raise SystemExit("Pendulum " + prop + " data was not removed exactly once")
    pendulum_content = pendulum_content.replace("challenges: challenges, practice: practice, ", "")
    write("modules/pendulum-content.js", pendulum_content)

    wave = read("modules/wave-lab.js")
    wave = wave.replace(
        "  lab.practiceIndex = Number.isInteger(lab.practiceIndex) ? lab.practiceIndex : 0; lab.practiceChoice = lab.practiceChoice === undefined ? '' : lab.practiceChoice;\n",
        "",
    )
    wave = wave.replace(
        "  lab.practiceFeedback = lab.practiceFeedback || null; lab.practiceOpen = !!lab.practiceOpen;\n",
        "",
    )
    wave = wave.replace("  function currentPractice() { return Content.practice[lab.practiceIndex % Content.practice.length]; }\n", "")
    wave = remove_function(wave, "renderPractice")
    wave = wave.replace("renderPractice() + renderRecords() + renderTheory() +", "renderRecords() + renderTheory() +")
    wave = remove_assignment(wave, "actions", "wave-submit-practice")
    wave = remove_assignment(wave, "actions", "wave-next-practice")
    wave = remove_assignment(wave, "changeActions", "wave-practice-answer")
    wave = wave.replace(
        "  document.addEventListener('toggle', function (event) { if (event.target && event.target.matches && event.target.matches('.wl-practice')) lab.practiceOpen = event.target.open; }, true);\n",
        "",
    )
    if re.search(r"practice|quiz", wave, re.I):
        raise SystemExit("Wave practice-question UI remains in Merdd 1.0")
    write("modules/wave-lab.js", wave)

    wave_content = read("modules/wave-content.js")
    wave_content, count = re.subn(
        r"(?ms)^  var practice = \[.*?^  \];\n",
        "",
        wave_content,
    )
    if count != 1:
        raise SystemExit("Wave practice question data was not removed exactly once")
    wave_content = wave_content.replace("practice: practice, ", "")
    write("modules/wave-content.js", wave_content)

    for relative, pattern in [
        ("projectile-lab.css", r"\.pm-(?:learning|practice|answer|feedback)"),
        ("pendulum-lab.css", r"\.pl-(?:challenge|practice|answer|feedback)"),
        ("wave-lab.css", r"\.wl-(?:practice|answer)"),
    ]:
        css = read(relative)
        css = "".join(
            line for line in css.splitlines(keepends=True)
            if not re.search(pattern, line)
        )
        write(relative, css)


def patch_copy():
    research = read("modules/research.js")
    research = research.replace("This document does not belong to the active workspace.",
                                "This document isn’t linked to your signed-in account.")
    research = research.replace("The document could not be duplicated in local storage.",
                                "Merdd couldn’t make a copy of this document on this device. Your original is unchanged.")
    write("modules/research.js", research)

    flashcards = read("modules/flashcards.js")
    if "function displayName()" not in flashcards:
        flashcards = flashcards.replace(
            "function profileName() { return Store.activeProfile(); }",
            "function profileName() { return Store.activeProfile(); }\n  function displayName() { return M.Profiles && typeof M.Profiles.current === 'function' ? M.Profiles.current() : 'your account'; }"
        )
    flashcards = flashcards.replace("Replace '+profileName()+'’s current flashcard library?",
                                    "Replace '+displayName()+'’s current flashcard library?")
    flashcards = flashcards.replace("Profile replaced from a validated JSON backup.",
                                    "Your flashcard library was restored from the validated backup.")
    flashcards = flashcards.replace("The daily goal was not saved. Your previously saved profile remains unchanged.",
                                    "The daily goal was not saved. Your previous settings remain unchanged.")
    flashcards = flashcards.replace("The card change was not saved; the existing profile remains unchanged.",
                                    "The card change was not saved. Your saved flashcards remain unchanged.")
    write("modules/flashcards.js", flashcards)

    sync = read("modules/sync.js")
    sync = sync.replace("Reconnecting to Lab...", "Reconnecting to Merdd...")
    sync = sync.replace(
        "The server rejected a stale write. Your queued local edit is still saved and will not be sent again until you choose.",
        "This paper has changed since you last saved it. Your local copy is still safe and will not be sent again until you choose which version to keep."
    )
    sync = sync.replace(
        "var permanentStatuses = [400, 404, 405, 413, 415, 422];",
        """var permanentStatuses = [400, 404, 405, 413, 415, 422];
  function isRecordPermissionError(code) {
    return ['record_owner_required','record_owner_unverified','administrator_required','account_identity_required'].indexOf(code) >= 0;
  }
  function isOwnershipError(code) {
    return code === 'record_owner_required' || code === 'record_owner_unverified';
  }"""
    )
    sync, park_count = re.subn(
        r"(?ms)^  function parkFailed\(entry, status\) \{.*?^  \}\n",
        """  function parkFailed(entry, status, errorCode) {
    var failed = M.store.read(failedKey, []);
    if (!Array.isArray(failed)) failed = [];
    failed.push({record: entry.record, queuedAt: entry.queuedAt, failedAt: new Date().toISOString(), status: status, error: errorCode || ''});
    if (failed.length > 50) failed = failed.slice(-50);
    M.store.write(failedKey, failed);
  }
""",
        sync,
        count=1,
    )
    if park_count != 1:
        raise SystemExit("Could not update failed-sync record storage")
    sync, reject_count = re.subn(
        r"(?ms)^  function reject\(entry, status, rejected\) \{.*?^  // Each step returns",
        """  function reject(entry, status, rejected, errorCode) {
    // Keep the local record intact. Ownership and permission failures must never
    // turn a published paper into a draft or overwrite its saved contents.
    removeEntry(entry);
    parkFailed(entry, status, errorCode);
    if (entry.record.kind === 'research' && !isOwnershipError(errorCode) && errorCode !== 'administrator_required') {
      revertArticleToDraft(entry.record);
    }
    rejected.push({kind:entry.record.kind, status:status, code:errorCode || ''});
  }
  function announceRejected(rejected) {
    if (!rejected.length) return;
    function has(code) { return rejected.some(function (item) { return item && item.code === code; }); }
    if (has('record_owner_required')) {
      M.toast('This paper belongs to a different Merdd account. The server did not change it, and your local copy remains on this device.');
    } else if (has('record_owner_unverified')) {
      M.toast('Merdd could not verify who owns this older paper, so it was not uploaded. Your local copy is still saved; ask the administrator to review it.');
    } else if (has('administrator_required')) {
      M.toast('Only a Merdd administrator can remove a published paper.');
    } else if (has('account_identity_required')) {
      M.toast('Merdd could not verify the display name for this account. Sign in again before publishing.');
    } else if (rejected.some(function (item) { return item && item.kind === 'research'; })) {
      M.toast('Merdd could not sync this paper. Your local copy is still available in Research. Check your connection and try again.');
    } else {
      M.toast('Merdd could not sync one item. It has been kept on this device, and the rest of your work can continue syncing.');
    }
  }
  // Each step returns""",
        sync,
        count=1,
    )
    if reject_count != 1:
        raise SystemExit("Could not update sync rejection handling")
    sync, one_count = re.subn(
        r"(?ms)^  async function sendOne\(entry, rejected\) \{.*?^  async function sendBatch",
        """  async function sendOne(entry, rejected) {
    var response = await apiFetch('records', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(entry.record)
    });
    var errorPayload = {};
    if (!response.ok) {
      try { errorPayload = await response.clone().json(); } catch (err) { /* Keep the original response available for retry handling. */ }
    }
    var errorCode = errorPayload && typeof errorPayload.error === 'string' ? errorPayload.error : '';
    if ((response.status === 401 || response.status === 403) && !isRecordPermissionError(errorCode)) {
      accessExpired();
      return 'stop';
    }
    if ((response.status === 401 || response.status === 403) && isRecordPermissionError(errorCode)) {
      reject(entry, response.status, rejected, errorCode);
      return 'next';
    }
    if (response.status === 429 || response.status === 503) {
      setStatus('Reconnecting to Merdd...');
      scheduleFlush(response.status === 429 ? retryDelayFor(response, 15000) : 30000);
      return 'stop';
    }
    if (response.status === 409 || response.status === 428) {
      if (errorCode === 'revision_conflict' || errorCode === 'revision_required') {
        recordConflict(entry, errorPayload.current, errorCode);
        return 'next';
      }
      if (response.status === 409) { reject(entry, response.status, rejected, errorCode); return 'next'; }
    }
    if (permanentStatuses.indexOf(response.status) >= 0) { reject(entry, response.status, rejected, errorCode); return 'next'; }
    if (!response.ok) { setStatus('Reconnecting to Merdd...'); scheduleFlush(30000); return 'stop'; }
    var result = await response.json();
    acknowledge(entry, result && result.record ? result : null);
    return 'next';
  }
  async function sendBatch""",
        sync,
        count=1,
    )
    if one_count != 1:
        raise SystemExit("Could not update single-record sync error handling")
    sync, batch_count = re.subn(
        r"(?ms)^  async function sendBatch\(queue, rejected\) \{.*?^  async function flush\(",
        """  async function sendBatch(queue, rejected) {
    var entries = nextBatch(queue);
    var response = await apiFetch('records/batch', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({records: entries.map(function (entry) { return entry.record; })})
    });
    var errorPayload = {};
    if (!response.ok) {
      try { errorPayload = await response.clone().json(); } catch (err) { /* Fall back to single-record sync if the batch response is incomplete. */ }
    }
    var errorCode = errorPayload && typeof errorPayload.error === 'string' ? errorPayload.error : '';
    if ((response.status === 401 || response.status === 403) && !isRecordPermissionError(errorCode)) {
      accessExpired();
      return 'stop';
    }
    if ((response.status === 401 || response.status === 403) && isRecordPermissionError(errorCode)) {
      entries.forEach(function (entry) { reject(entry, response.status, rejected, errorCode); });
      return 'next';
    }
    if (response.status === 404 || response.status === 405) { batchSupported = false; return 'next'; }
    if (response.status === 409 || response.status === 428) { batchSupported = false; return 'next'; }
    if (response.status === 429 || response.status === 503) {
      setStatus('Reconnecting to Merdd...');
      scheduleFlush(response.status === 429 ? retryDelayFor(response, 15000) : 30000);
      return 'stop';
    }
    if (!response.ok) {
      if (permanentStatuses.indexOf(response.status) >= 0) { batchPause = 5; return 'next'; }
      setStatus('Reconnecting to Merdd...');
      scheduleFlush(30000);
      return 'stop';
    }
    var payload = await response.json();
    var results = payload && Array.isArray(payload.results) ? payload.results : [];
    var transient = false;
    entries.forEach(function (entry, index) {
      var result = results[index];
      var matches = result && result.kind === entry.record.kind && result.id === entry.record.id;
      var code = matches && typeof result.error === 'string' ? result.error : '';
      var status = matches ? Number(result.status) : 0;
      if (matches && result.ok) acknowledge(entry, result);
      else if (matches && ((status === 409 && code === 'revision_conflict') || (status === 428 && code === 'revision_required'))) recordConflict(entry, result.current, code);
      else if (matches && (permanentStatuses.indexOf(status) >= 0 || ((status === 401 || status === 403) && isRecordPermissionError(code)))) reject(entry, status, rejected, code);
      else transient = true;
    });
    if (transient) { setStatus('Reconnecting to Merdd...'); scheduleFlush(30000); return 'stop'; }
    return 'next';
  }
  async function flush(""",
        sync,
        count=1,
    )
    if batch_count != 1:
        raise SystemExit("Could not update batch sync error handling")
    write("modules/sync.js", sync)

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
    remove_atlas_quiz()
    remove_periodic_quizzes()
    remove_anatomy_quiz()
    remove_science_practice()
    remove_simulation_practice()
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
    atlas = read("modules/maps.js")
    if re.search(r"quiz|question|nigeriaAtlasPractice|atlasQuiz|challenge|practice", atlas, re.I):
        raise SystemExit("Question-based map activities remain in Merdd 1.0")
    if (root / "data/nigeria-atlas-practice.json").exists():
        raise SystemExit("Retired Atlas question dataset remains in Merdd 1.0")
    if "nigeria-atlas-practice.json" in read("sw.js"):
        raise SystemExit("Retired Atlas question dataset remains in the offline precache")
    if re.search(r"\.atlas-(?:map-hint|quiz|performance)", read("maps.css")):
        raise SystemExit("Retired Atlas quiz styling remains in Merdd 1.0")
    print("Account personalization, account-scoped storage, non-destructive legacy handling, and complete question-feature removal applied.")

if __name__ == "__main__":
    main()
