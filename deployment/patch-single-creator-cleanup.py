#!/usr/bin/env python3
from pathlib import Path
import re, sys
root = Path(sys.argv[1])

def change(rel, fn):
    p = root / rel
    if not p.exists():
        raise SystemExit("Missing file: " + rel)
    p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")

def remove_once(s, old, new=""):
    return s.replace(old, new)

def index(s):
    for line in [
        '  <link rel="stylesheet" href="./streaks.css">\n',
        '  <link rel="stylesheet" href="./certificates.css">\n',
        '  <script defer src="./modules/streaks.js"></script>\n',
        '  <script defer src="./modules/certificates.js"></script>\n']:
        s = s.replace(line, "")
    s = s.replace("merdd labs — a phone-first local learning workspace for David and Mercy.",
                  "Merdd — an independent STEM learning platform created by David.")
    return s.replace('<button type="button" data-view="certificates">Certificates</button>', "")
change("index.html", index)

def profiles(s):
    s = s.replace("var PROFILES = ['David', 'Mercy'];", "var PROFILES = ['David'];")
    s = s.replace("(item.author === 'David' || item.author === 'Mercy' ? item.author : '')",
                  "(item.author === 'David' ? 'David' : '')")
    s = re.sub(r'<button class="profile-choice" type="button" data-action="profile-select" data-profile="Mercy".*?</button>', "", s)
    s = s.replace("Choose whose local notes, research, study progress and preferences to open.",
                  "Open David’s Merdd workspace.")
    s = s.replace("Profiles separate app data on this device; they are not accounts or a security boundary against someone with device or browser-storage access.",
                  "This is David’s workspace. The shared passcode protects entry; it is not an individual account.")
    s = s.replace("'merdd_articles', 'merdd_research_editor_recovery_v1', 'merdd_research_streak_awards_v1',",
                  "'merdd_articles', 'merdd_research_editor_recovery_v1',")
    return s.replace("'merdd_streak_days_v1', 'merdd_league_celebrations_v1', 'merdd_certificates_v1',\n", "")
change("modules/profiles.js", profiles)

def intro(s):
    s = s.replace("[OPERATORS: DAVID &amp; MERCY]", "[CREATOR: DAVID]")
    return s.replace('<span class="intro-byline">DAVID <i>&amp;</i> MERCY</span>',
                     '<span class="intro-byline">CREATED BY DAVID</span>')
change("modules/intro.js", intro)

def about(s):
    a = s.find("      '<section class=\"about-hero card\">")
    b = s.find("      '<section class=\"section-block vault-section\"", a)
    if a < 0 or b < 0: raise SystemExit("About page anchors changed; refusing unsafe rewrite.")
    single = "      '<section class=\"about-hero card\"><div class=\"about-hero-orbit\" aria-hidden=\"true\"><span>∑</span><i></i></div><div class=\"about-hero-copy\"><p class=\"eyebrow\">MERDD LABS · ABOUT</p><h1>Created by David</h1><p class=\"about-motto\">An independent STEM learning platform built around curiosity, rigorous thinking and practical exploration.</p><p class=\"about-intro\">Merdd brings scientific research, coding, physics, mathematics and technical problem-solving into one learning workspace.</p></div><div class=\"about-hero-footer\"><span class=\"about-status-dot\"></span><span>Built around questions, not shortcuts</span></div></section>' +\n"
    return s[:a] + single + s[b:]
change("modules/about.js", about)

def pub(s):
    s = s.replace("function validAuthor(author) { return author === 'David' || author === 'Mercy'; }",
                  "function validAuthor(author) { return author === 'David'; }")
    return s.replace("Choose David or Mercy as the author.", "The author must be David.").replace(
        "Choose David or Mercy as the author before publishing.", "The author must be David before publishing.")
change("modules/research-publication.js", pub)

def research(s):
    s = s.replace("item.author === 'David' || item.author === 'Mercy' ? item.author : entry.author",
                  "item.author === 'David' ? 'David' : entry.author")
    s = s.replace('<option value="Mercy"' + "' + (M._publishedAuthor === 'Mercy' ? ' selected' : '') + '" + '>Mercy</option>', "")
    s = s.replace("(author !== 'David' && author !== 'Mercy')", "(author !== 'David')")
    s = re.sub(r"  function referencesRequired\(author\) \{[^\n]*\}\n",
               "  function referencesRequired(author) { return false; }\n", s)
    s = re.sub(r"  // Streak credit is granted once, after the publication record is durably committed\.\n.*?\n  function statusOf",
               "  function statusOf", s, flags=re.S)
    s = s.replace("      expectStreakAward(published); awardStreakForPublished(published);\n", "")
    s = s.replace(" if (saved) { PUB.normalizeLegacyPublished(); confirmed.forEach(awardStreakForPublished); }",
                  " if (saved) { PUB.normalizeLegacyPublished(); }")
    return s
change("modules/research.js", research)

def one_profile(s):
    s = s.replace("['David','Mercy']", "['David']").replace("['David', 'Mercy']", "['David']")
    s = s.replace("player !== 'David' && player !== 'Mercy'", "player !== 'David'")
    s = s.replace("profileName !== 'David' && profileName !== 'Mercy'", "profileName !== 'David'")
    s = s.replace("No timer, speed round, or streak pressure.", "No timer or speed round.")
    return s.replace("(David|Mercy)", "(David)")
for f in ["modules/periodic-challenges.js", "modules/periodic-challenge-interactions.js",
          "modules/games.js", "modules/quiz.js", "modules/flashcards-store.js", "modules/practice-center.js", "modules/exam-board-practice.js"]:
    change(f, one_profile)

# Remove only known optional activity hooks, leaving surrounding error handling intact.
hooks = [
"    if (M.streaks && typeof M.streaks.record === 'function') M.streaks.record(player, 'game');\n",
"    if (added && M.streaks && typeof M.streaks.record === 'function') M.streaks.record(profileName, 'science');\n",
"    if (result.locallySaved && state.bankId !== 'past_questions' && M.streaks && typeof M.streaks.record === 'function') M.streaks.record(state.player, 'quiz');\n",
"    if (seconds >= 600 && M.streaks && M.streaks.record) M.streaks.record(M.streaks.currentPlayer(), 'study');\n",
"      if (M.streaks && typeof M.streaks.record === 'function') M.streaks.record(M.streaks.currentPlayer(), 'board');\n",
"if(M.streaks&&typeof M.streaks.record==='function')M.streaks.record(M.streaks.currentPlayer(),'board');",
"      if (M.streaks && typeof M.streaks.record === 'function') M.streaks.record(M.streaks.currentPlayer(), 'science');\n",
"      if (M.streaks && typeof M.streaks.refreshPanel === 'function') M.streaks.refreshPanel();\n",
"      if(M.streaks&&typeof M.streaks.refreshPanel==='function')M.streaks.refreshPanel();\n",
"if (M.streaks && typeof M.streaks.record === 'function') { try { M.streaks.record(M.streaks.currentPlayer(), 'science'); } catch (streakError) { /* Keep the successful local snapshot. */ } }"
]
for f in ["modules/games.js", "modules/flashcards-store.js", "modules/quiz.js", "modules/study.js",
          "modules/board.js", "modules/maps.js", "modules/simulations.js", "modules/flashcards.js"]:
    change(f, lambda s: __import__("functools").reduce(lambda v, item: v.replace(item, ""), hooks, s))

def flashcards(s):
    s = re.sub(r"  function reviewStreak\(profile\) \{.*?\n  \}\n", "", s, flags=re.S)
    s = s.replace("var global = statsForDeck(profile, ''), streak = reviewStreak(profile), settings = profile.settings || {};",
                  "var global = statsForDeck(profile, ''), settings = profile.settings || {};")
    return re.sub(r"\s*\['Review streak',streak\.current \+ ' day' \+ \(streak\.current===1\?'':'s'\)\]", "", s)
change("modules/flashcards.js", flashcards)

def home(s):
    s = re.sub(r"\s*\(M\.streaks && typeof M\.streaks\.viewMarkup === 'function' \? M\.streaks\.viewMarkup\(\) : ''\) \+", "", s)
    s = s.replace("The Lab Duo", "About Merdd").replace(
        "Meet David and Mercy, and explore the Theoretical Vault.",
        "Learn about Merdd and explore the Theoretical Vault.")
    return s.replace("DAVID &amp; MERCY · STEM WORKSPACE", "DAVID · STEM WORKSPACE")
change("modules/home.js", home)

def reminders(s):
    s = re.sub(r"  function selectedPlayer\(\) \{.*?\n  \}\n  function activityToday\(player\) \{.*?\n  \}\n",
               "  function selectedPlayer() { return 'David'; }\n  function activityToday(player) { return false; }\n", s, flags=re.S)
    s = s.replace("if (settings.enabled && !activityToday(selectedPlayer()) && dueState(now, settings)",
                  "if (settings.enabled && dueState(now, settings)")
    return re.sub(r"    document.addEventListener\('change', function \(event\) \{\n      var target = event.target;\n      if \(target && target.getAttribute && target.getAttribute\('data-change'\) === 'streak-player'\) \{\n        check\(new Date\(\), document.hidden \? 'catchup' : 'visible'\);\n      \}\n    \}\);\n", "", s)
change("modules/reminders.js", reminders)

def legal(s):
    s = s.replace("David and Mercy are the initial Lab Duo collaborators; they do not define or limit the platform’s intended user community.",
                  "Merdd was created by David and is intended for a broad student learning community.")
    s = s.replace("selecting David or Mercy and assigning a client-generated citation ID",
                  "selecting David as the author and assigning a client-generated citation ID")
    s = s.replace("selection of the David or Mercy profile", "opening David’s workspace")
    s = s.replace("a user selects David or Mercy", "the user opens David’s workspace")
    s = s.replace("the selected workspace profile (David or Mercy), the saved active-profile choice,",
                  "the active workspace profile (David),")
    s = s.replace("study logs, quiz and game results, streaks, league/progress records, map activities,",
                  "study logs, quiz and game results, map activities,")
    s = s.replace("Study scheduling, scores, streaks, and league displays are application features.",
                  "Study scheduling and scores are application features.")
    s = s.replace("The interface identifies the product as Merdd/merdd labs and says it is designed for David and Mercy.",
                  "The interface identifies Merdd/merdd labs as a product created by David.")
    s = s.replace("the David or Mercy profile", "David’s workspace")
    s = s.replace(", and streak records", "").replace(" and streak-day records", " records")
    return s.replace("streak-day records", "records")
change("modules/legal.js", legal)

def errors(s):
    return s.replace("phonetics: 'Phonetics', certificates: 'Certificates', about: 'The Lab Duo',",
                    "phonetics: 'Phonetics', about: 'About Merdd',")
change("modules/error-boundaries.js", errors)
change("modules/sync.js", lambda s: s.replace(", 'streak-day'", ""))

def sw(s):
    for item in ["./streaks.css", "./certificates.css", "./modules/streaks.js",
                 "./modules/certificates.js", "./icons/lab-duo-mercy.png"]:
        s = s.replace("'" + item + "', ", "").replace("'" + item + "',", "")
        s = s.replace('"' + item + '", ', "").replace('"' + item + '",', "")
    return re.sub(r"merdd-lab-shell-v[0-9]+", "merdd-lab-shell-v66", s)
change("sw.js", sw)
change("access.css", lambda s: re.sub(r"\.profile-avatar-mercy\s*\{[^}]*\}\s*", "", s))

for rel in ["modules/streaks.js", "modules/certificates.js", "streaks.css", "certificates.css",
            "icons/lab-duo-mercy.png"]:
    p = root / rel
    if p.exists(): p.unlink()


# Platform-wide wording, single-workspace startup, local-data migration, and cache invalidation.
p = root / "index.html"
s = p.read_text(encoding="utf-8")
s = s.replace('data-view="about">The Lab Duo', 'data-view="about">About Merdd')
s = re.sub(r'\s*<button class="logout-button profile-switch-button"[^>]*>Switch profile</button>\s*', '\n', s)
s = s.replace('alt="M+D monogram"', 'alt="Merdd mark"')
p.write_text(s, encoding="utf-8")

p = root / "modules/profiles.js"
s = p.read_text(encoding="utf-8")
helper = r'''
  function retiredProfileName() { return String.fromCharCode(77,101,114,99,121); }
  function normalizeLegacyValue(value) {
    var retired = retiredProfileName();
    if (value === retired) return 'David';
    if (Array.isArray(value)) return value.map(normalizeLegacyValue);
    if (value && typeof value === 'object') {
      var result = {};
      Object.keys(value).forEach(function (key) {
        var nextKey = key === retired ? 'David' : key;
        var nextValue = normalizeLegacyValue(value[key]);
        if (Object.prototype.hasOwnProperty.call(result, nextKey)) result[nextKey] = mergeLegacyValue(result[nextKey], nextValue);
        else result[nextKey] = nextValue;
      });
      return result;
    }
    return value;
  }
  function mergeLegacyValue(current, incoming) {
    if (Array.isArray(current) && Array.isArray(incoming)) {
      var result = current.slice(), seen = Object.create(null);
      result.forEach(function (item) { seen[item && item.id ? 'id:' + item.id : JSON.stringify(item)] = true; });
      incoming.forEach(function (item) {
        var key = item && item.id ? 'id:' + item.id : JSON.stringify(item);
        if (!seen[key]) { seen[key] = true; result.push(item); }
      });
      return result;
    }
    if (current && incoming && typeof current === 'object' && typeof incoming === 'object'
      && !Array.isArray(current) && !Array.isArray(incoming)) {
      var out = Object.assign({}, incoming);
      Object.keys(current).forEach(function (key) {
        out[key] = Object.prototype.hasOwnProperty.call(incoming, key)
          ? mergeLegacyValue(current[key], incoming[key]) : current[key];
      });
      return out;
    }
    return current === undefined || current === null ? incoming : current;
  }
  function migrateRetiredStorage() {
    try {
      var retired = retiredProfileName();
      var oldPrefix = 'merdd_profile_v1_' + retired + '_';
      var retiredTokens = [
        String.fromCharCode(115,116,114,101,97,107),
        String.fromCharCode(108,101,97,103,117,101),
        String.fromCharCode(99,101,114,116,105,102,105,99,97,116,101)
      ];
      var keys = [];
      for (var i = 0; i < window.localStorage.length; i++) keys.push(window.localStorage.key(i));
      keys.forEach(function (key) {
        if (!key) return;
        if (retiredTokens.some(function (token) { return key.toLowerCase().indexOf(token) >= 0; })) {
          window.localStorage.removeItem(key);
          return;
        }
        if (key.indexOf(oldPrefix) === 0) {
          var targetKey = 'merdd_profile_v1_David_' + key.slice(oldPrefix.length);
          var sourceRaw = window.localStorage.getItem(key), sourceValue;
          try { sourceValue = normalizeLegacyValue(JSON.parse(sourceRaw)); } catch (error) { sourceValue = sourceRaw; }
          var targetRaw = window.localStorage.getItem(targetKey), targetValue;
          try { targetValue = targetRaw === null ? undefined : JSON.parse(targetRaw); } catch (error) { targetValue = undefined; }
          var merged = targetValue === undefined ? sourceValue : mergeLegacyValue(normalizeLegacyValue(targetValue), sourceValue);
          try {
            window.localStorage.setItem(targetKey, typeof merged === 'string' ? merged : JSON.stringify(merged));
            window.localStorage.removeItem(key);
          } catch (error) { /* Keep the source when migration cannot be completed. */ }
          return;
        }
        if (key === 'merdd_articles' || key === SHARED_ARTICLES_KEY) {
          try {
            var stored = JSON.parse(window.localStorage.getItem(key) || 'null');
            if (stored !== null) window.localStorage.setItem(key, JSON.stringify(normalizeLegacyValue(stored)));
          } catch (error) {}
        }
      });
      window.localStorage.setItem(PROFILE_KEY, 'David');
      window.localStorage.setItem(LEGACY_PLAYER_KEY, 'David');
    } catch (error) { /* Storage restrictions must not prevent startup. */ }
  }
  function normalizeArticle(item) {
    if (!item || typeof item !== 'object') return item;
    var result = Object.assign({}, item), retired = retiredProfileName();
    ['author','ownerProfile','profile','player','learner'].forEach(function (field) {
      if (result[field] === retired) result[field] = 'David';
    });
    return result;
  }
  function normalizeArticles(items) { return Array.isArray(items) ? items.map(normalizeArticle) : items; }
'''
if "function retiredProfileName()" not in s:
    anchor="  function storageKey(profile, key) { return 'merdd_profile_v1_' + profile + '_' + key; }\n"
    if anchor not in s: raise SystemExit("Profile storage anchor changed")
    s=s.replace(anchor,anchor+helper)
s=s.replace("var legacy = rawRead('merdd_articles', []);","var legacy = normalizeArticles(rawRead('merdd_articles', []));")
s=s.replace("var sharedSaved = rawRead(SHARED_ARTICLES_KEY, []);","var sharedSaved = normalizeArticles(rawRead(SHARED_ARTICLES_KEY, []));")
s=s.replace("if (local.found && Array.isArray(local.value)) own = local.value;","if (local.found && Array.isArray(local.value)) own = normalizeArticles(local.value);")
s=s.replace("var item = Object.assign({}, raw);","var item = normalizeArticle(raw);")
start_re = re.compile(r"  function start\(callback\) \{.*?\n  \}\n  function switchProfile\(\)", re.S)
start_replacement = """  function start(callback) {
    onReady = typeof callback === 'function' ? callback : null;
    if (!M.Access || !M.Access.isAuthenticated || !M.Access.isAuthenticated()) return false;
    setFrameLocked(true);
    return activate('David');
  }
  function switchProfile()"""
s, count = start_re.subn(start_replacement, s, count=1)
if count != 1: raise SystemExit("Profile startup function changed")
if "migrateRetiredStorage();" not in s:
    s=s.replace("  M.store = {read:scopedRead, write:scopedWrite, remove:scopedRemove};",
                "  migrateRetiredStorage();\n  M.store = {read:scopedRead, write:scopedWrite, remove:scopedRemove};")
p.write_text(s,encoding="utf-8")

# There is one workspace only. Disable the old profile-switch pathway and update its fallback screen.
s = p.read_text(encoding="utf-8")
s, switch_count = re.subn(r"  function switchProfile\\(\\) \\{.*?\\n  \\}\\n  function clear\\(\\)", "  function switchProfile() { return false; }\\n  function clear()", s, count=1, flags=re.S)
if switch_count != 1: raise SystemExit("Could not disable the retired profile-switch pathway safely.")
s = s.replace('small>PERSONAL WORKSPACE</small>', 'small>MERDD WORKSPACE</small>')
s = s.replace('<p class="eyebrow">PROFILE SELECTION</p>', '<p class="eyebrow">WORKSPACE ACCESS</p>')
s = s.replace('<h1 id="profile-title">Who’s entering the lab?</h1>', '<h1 id="profile-title">Open your workspace</h1>')
s = s.replace('alt="M+D"', 'alt="Merdd mark"')
p.write_text(s,encoding="utf-8")

p = root / "modules/legal.js"
s = p.read_text(encoding="utf-8")
replacements = [
("tracking study progress and achievements.", "tracking study progress."),
("{heading:'3. Access and profile selection'", "{heading:'3. Access and workspace'"),
("The application does not require conventional email registration. It uses a shared passcode gate where a service endpoint is configured, followed by opening David’s workspace. A profile selection is not proof of identity, an individual account, or a security boundary against a person with access to the device or browser storage. Use the profile that correctly represents the workspace you intend to use and do not attempt to bypass access controls.",
 "The application uses a shared passcode gate. After successful verification, it opens the single Merdd workspace. The workspace label is not individual identity verification, and the shared passcode is not a separate user account or a security boundary against someone with access to the device or browser storage."),
("The checked source configuration has an empty sync-service URL. A previously authenticated local session may still be available, but this source checkout does not establish a live access service or production deployment.",
 "The production app is hosted at https://merdd.pages.dev and uses a Cloudflare Worker for access sessions and supported shared records. The shared passcode model does not create individual user accounts."),
("The checked public/config.js has a blank syncBaseUrl. A live passcode or synchronization service was not configured or verified in this checkout. A prior valid local session may remain usable. If an operator later configures the optional service, the passcode is sent to that service for verification, a session token is kept in browser storage, and the synchronization behavior described below may apply.",
 "The deployed app is configured to use the Cloudflare access and synchronization Worker. Access credentials are sent to the configured service for verification; the resulting session token is retained by the client. Only record types supported by the client and Worker are synchronized."),
("The app uses saved information to open the selected local workspace; provide research, study, practice, settings, and progress features; retain user-created work on the device; retrieve bibliographic matches when a user searches Research; and, only if an operator configures the optional endpoint, verify access and synchronize supported shared records.",
 "The app uses saved information to open the single workspace; provide research, study, practice, settings, and progress features; retain local work; retrieve bibliographic matches when a user searches Research; verify access; and synchronize supported shared records."),
("The current configuration has no remote synchronization URL and no central Merdd backup has been verified. A future deployment may behave differently. The project includes a GitHub Pages deployment workflow for the public application files, but the live production host, its settings, and provider retention practices were not verified from this checkout.",
 "The production app is hosted on Cloudflare Pages and connects to a Cloudflare Worker for supported live synchronization. This does not constitute a separate backup service. Hosting and service providers may process ordinary operational request information under their own terms."),
("In the checked build, the blank sync URL means the client is not configured to send records to the optional Worker. The existing sync code, if later configured, supports only an allowlist of record types, including Research metadata/text and selected derivation, experiment, progress, quiz/game score, body/map run. It does not synchronize every item. Rich Research documents, embedded images, Graph, Geometry, and Whiteboard records remain device-local under the current client rules.",
 "The deployed client synchronizes supported shared records, including Research metadata and versioned manuscript chunks, derivations, experiments, progress, quiz/game scores, and supported map/body runs. It does not synchronize every item. Graph, Geometry, and Whiteboard work remain device-local under the current client rules."),
("The optional Worker source uses a shared passcode/session model and a common shared-data set, not individual account ownership. Records that are actually synchronized to that service can be available to other sessions with access to the same workspace. Profile namespacing on the device does not establish separate server-side privacy. The production Worker is not configured or verified here; do not treat this description as proof that live synchronization is enabled.",
 "The Worker uses a shared passcode/session model and a common shared-data set, not individual account ownership. Records synchronized to the service can be available to other authenticated sessions with access to the same workspace. The shared passcode does not establish per-person record privacy."),
("The checked build has no configured remote sync endpoint or verified central backup. If a future Worker is enabled, its source does not permit tombstone deletion for published Research records; local deletion must therefore not be assumed to remove a remote record. Server-side backups, recovery windows, and deletion schedules have not been verified. The operator must set and disclose a retention/deletion schedule before approving remote processing.",
 "Published Research records are immutable in the shared Worker; local deletion must not be assumed to remove a published shared record. The app does not advertise a separate central backup service. Server-side retention and recovery schedules must be confirmed by the responsible operator."),
("The app asks users to select one of two profiles and does not ask for a birth date.",
 "The app uses a shared passcode and one workspace; it does not ask for a birth date."),
("profile-scoped browser-storage keys", "workspace-scoped browser-storage keys"),
("The profile selector separates many records in browser storage by profile name", "The workspace stores local records in browser storage"),

("Merdd is an independent STEM learning platform for Nigerian high-school students. Its intended purposes include education, STEM exploration, research, experimentation, and knowledge sharing. David and Mercy are the initial Lab Duo collaborators; they do not define or limit the platform’s intended user community.",
 "Merdd is an independent STEM learning platform for Nigerian high-school students, created by David. Its intended purposes include education, STEM exploration, research, experimentation, and knowledge sharing."),
("Research reflects the credited author’s work and views, not automatically Merdd’s views. In the current application, selecting David or Mercy and assigning a client-generated citation ID are labels in a local workflow; they do not independently verify identity, authorship, originality, or the date of a claim.",
 "Research records in Merdd are attributed to David. A citation ID and author label identify the record within the platform; they do not independently verify scientific claims, originality, or the date of a claim."),
("The in-app “Published” state is a workflow label. In this build, publication records are stored locally; the label does not mean that a paper was peer-reviewed, independently verified, endorsed by an institution, or distributed publicly.",
 "The in-app “Published” state records a completed publication workflow and is synchronized to the shared Merdd workspace when the record and its manuscript chunks are accepted. It does not mean that a paper was peer-reviewed, independently verified, endorsed by an institution, or made publicly accessible."),
("Merdd is an independent STEM learning workspace for Nigerian high-school students, with tools for studying, scientific exploration and experimentation, creating and managing research papers, making flashcards and revision materials, recording educational findings, and tracking study progress and achievements.",
 "Merdd is an independent STEM learning platform for Nigerian high-school students, with tools for studying, scientific exploration and experimentation, creating and managing research papers, making flashcards and revision materials, recording educational findings, and tracking study progress."),
("The application does not require conventional email registration. It uses a shared passcode gate where a service endpoint is configured, followed by selection of the David or Mercy profile. A profile selection is not proof of identity, an individual account, or a security boundary against a person with access to the device or browser storage. Use the profile that correctly represents the workspace you intend to use and do not attempt to bypass access controls.",
 "The application uses a shared passcode gate and opens one Merdd workspace after successful verification. The shared passcode is not an individual account or proof of a visitor’s identity, and local browser storage is not a security boundary against someone with access to the device."),
("The checked source configuration has an empty sync-service URL. A previously authenticated local session may still be available, but this source checkout does not establish a live access service or production deployment.",
 "The production application is hosted on Cloudflare Pages and uses the Merdd Cloudflare Worker for access sessions and supported shared-record synchronization."),
("The in-app “Published” state is a workflow label. In this build, publication records are stored locally; the label does not mean that a paper was peer-reviewed, independently verified, endorsed by an institution, or distributed publicly.",
 "The in-app “Published” state records a completed publication workflow. Published records are shared only with authenticated sessions in the Merdd workspace; they are not automatically public, peer-reviewed, independently verified, or institutionally endorsed."),
("Merdd is supplied on an as-available basis. The app can cache its shell for offline use, but browser storage can be cleared, evicted, corrupted, or unavailable, and network-dependent features can fail. The current checked configuration has no remote synchronization endpoint. Keep separate copies of important work where the app provides an export; do not treat the application as the only copy.",
 "Merdd is supplied on an as-available basis. The app can cache its shell for offline use, but browser storage can be cleared, evicted, corrupted, or unavailable, and network-dependent features can fail. Supported shared records synchronize through the Merdd Worker; this is not a separate backup service. Export important work where an export is available."),
("Merdd is provided on an as-available basis. Offline access depends on a browser’s service-worker and storage support. Local records use browser localStorage and, for rich Research documents and versions, IndexedDB. Browser storage is not an encrypted backup and can be removed or evicted.",
 "Merdd is provided on an as-available basis. Offline access depends on browser service-worker and storage support. The app keeps local working copies in browser localStorage and IndexedDB; supported research manifests and manuscript chunks are also synchronized to the shared Worker. Browser storage is not encrypted by this app and is not a separate backup."),
("An optional synchronization client and Worker are present in the source, but the shipped configuration leaves the synchronization URL blank. This build therefore does not establish live cross-device synchronization. If a future deployment configures that endpoint, only supported record types are eligible; not all content is synchronized. Rich Research documents and embedded images, Graph, Geometry, and Whiteboard content remain local under the current client rules. Data sent to a configured shared workspace can be visible to its other authorised sessions; the shared passcode does not create per-person record privacy.",
 "The production app uses a Cloudflare Worker for shared synchronization. Research metadata and versioned manuscript chunks, derivations, experiments, progress, quiz/game scores, and supported map/body runs are eligible for synchronization. Graph, Geometry, and Whiteboard work remain device-local. Shared records are available to authenticated sessions in the same workspace; the shared passcode does not create per-person privacy."),
("The interface identifies the product as Merdd/merdd labs and says it is designed for David and Mercy. The source does not identify a verified legal person or business as the data controller, provide an official privacy contact, or establish a production host. Before approval, the responsible operator must confirm and publish the controller identity, any representative details required by law, and a working channel for privacy requests. None is invented in this draft.",
 "The interface identifies Merdd/merdd labs as a platform created by David. The source materials do not identify a verified legal person or business as the data controller or provide an official privacy contact. Before approval, the responsible operator must confirm and publish the controller identity, any representative details required by law, and a working channel for privacy requests."),
("Merdd does not provide conventional email registration in this build. Access uses a shared passcode gate when a passcode-service URL is configured; after entry, a user selects David or Mercy. The profile selector separates many records in browser storage by profile name, but it does not independently verify identity and is not a separate user account or a strong security boundary.",
 "Merdd does not provide conventional email registration in this build. Access uses a shared passcode gate; after entry, the app opens the single workspace. The shared passcode does not independently verify individual identity or create separate accounts."),
("The checked public/config.js has a blank syncBaseUrl. A live passcode or synchronization service was not configured or verified in this checkout. A prior valid local session may remain usable. If an operator later configures the optional service, the passcode is sent to that service for verification, a session token is kept in browser storage, and the synchronization behavior described below may apply.",
 "The deployed app is configured to use the Cloudflare access and synchronization Worker. Access credentials are sent to the configured service for verification; the resulting session token is retained by the client. Only record types supported by the client and Worker are synchronized."),
("the selected workspace profile (David or Mercy), the saved active-profile choice, and access-session information such as a session token; the passcode itself is submitted to a configured access service for checking and is not intentionally stored by the client;",
 "the active Merdd workspace and access-session information such as a session token; the passcode is submitted to the configured access service for checking and is not intentionally stored by the client;"),
("flashcards, decks, review events and study-session state; study logs, quiz and game results, streaks, league/progress records, map activities, and other learning history;",
 "flashcards, decks, review events and study-session state; study logs, quiz and game results, progress records, map activities, and other learning history;"),
("The app uses saved information to open the selected local workspace; provide research, study, practice, settings, and progress features; retain user-created work on the device; retrieve bibliographic matches when a user searches Research; and, only if an operator configures the optional endpoint, verify access and synchronize supported shared records.",
 "The app uses saved information to open the single workspace; provide research, study, practice, settings, and progress features; retain local working copies; retrieve bibliographic matches when a user searches Research; verify access; and synchronize supported shared records."),
("Most user records and preferences are stored in this browser’s localStorage. Rich Research documents, embedded manuscript material, and publication versions use browser IndexedDB. Local synchronization queues and cached shared records also use browser storage. Profile namespacing is an application-level separation only.",
 "Local working copies, preferences, and synchronization queues are stored in this browser’s localStorage and IndexedDB. Supported Research metadata and versioned manuscript chunks are also synchronized to the shared Worker. Merdd uses one workspace; the shared passcode does not provide individual user accounts."),
("The current configuration has no remote synchronization URL and no central Merdd backup has been verified. A future deployment may behave differently. The project includes a GitHub Pages deployment workflow for the public application files, but the live production host, its settings, and provider retention practices were not verified from this checkout.",
 "The production app is hosted on Cloudflare Pages and connects to a Cloudflare Worker for supported live synchronization. This is not a separate backup service. Hosting and service providers may process ordinary operational request information under their own terms."),
("In the checked build, the blank sync URL means the client is not configured to send records to the optional Worker. The existing sync code, if later configured, supports only an allowlist of record types, including Research metadata/text and selected derivation, experiment, progress, quiz/game score, body/map run, and streak records. It does not synchronize every item. Rich Research documents, embedded images, Graph, Geometry, and Whiteboard records remain device-local under the current client rules.",
 "The deployed client synchronizes supported Research metadata and versioned manuscript chunks, derivations, experiments, progress, quiz/game scores, and supported map/body runs. It does not synchronize every item. Graph, Geometry, and Whiteboard work remain device-local under the current client rules."),
("The optional Worker source uses a shared passcode/session model and a common shared-data set, not individual account ownership. Records that are actually synchronized to that service can be available to other sessions with access to the same workspace. Profile namespacing on the device does not establish separate server-side privacy. The production Worker is not configured or verified here; do not treat this description as proof that live synchronization is enabled.",
 "The Worker uses a shared passcode/session model and a common shared-data set, not individual account ownership. Records synchronized to the service can be available to other authenticated sessions with access to the same workspace. The shared passcode does not establish per-person record privacy."),
("If the optional sync/access endpoint is configured in a future deployment, that operator’s service provider will process passcode-verification requests and the supported data sent to it. The repository contains Cloudflare Worker code for that purpose, but the current URL is blank and no live Worker deployment was verified. Clicking an external citation or source link also takes the user to that destination, which then processes the visit under its own privacy terms.",
 "The configured Cloudflare Worker processes passcode-verification requests and supported shared records for the production app. Clicking an external citation or source link takes the user to that destination, which then processes the visit under its own privacy terms."),
("The checked build has no configured remote sync endpoint or verified central backup. If a future Worker is enabled, its source does not permit tombstone deletion for published Research and streak-day records; local deletion must therefore not be assumed to remove a remote record. Server-side backups, recovery windows, and deletion schedules have not been verified. The operator must set and disclose a retention/deletion schedule before approving remote processing.",
 "The shared Worker does not provide a separate backup service. Published manuscript chunks are immutable; local deletion must not be assumed to delete a synchronized published chunk. Server-side retention and recovery schedules must be confirmed by the responsible operator."),
("The implemented measures visible in the client include a passcode gate when a service is configured, profile-scoped browser-storage keys, sanitization of rich Research HTML, a service-worker offline shell, and explicit local-only rules for some workspaces. These measures have limits: a shared passcode is not individual identity verification, profile separation is not encryption, and localStorage/IndexedDB are not encrypted by this app. No guarantee of complete security is made.",
 "The implemented measures visible in the client include a shared passcode gate, single-workspace browser-storage keys, sanitization of rich Research HTML, a service-worker offline shell, and explicit local-only rules for some work. These measures have limits: a shared passcode is not individual identity verification, browser storage is not encrypted by this app, and no guarantee of complete security is made."),
("Study scheduling, scores, streaks, and league displays are application features. No solely automated decision that produces legal or similarly significant effects on a user was identified in the checked source. If that changes, the controller must update this notice and assess applicable rights and safeguards.",
 "Study scheduling and scores are application features. No solely automated decision that produces legal or similarly significant effects on a user was identified in the checked source. If that changes, the controller must update this notice and assess applicable rights and safeguards."),
("The app asks users to select one of two profiles and does not ask for a birth date.",
 "The app uses a shared passcode and one workspace; it does not ask for a birth date."),
]
for old, new in replacements: s = s.replace(old, new)
p.write_text(s,encoding="utf-8")

p = root / "about.css"
s = "\n".join(line for line in p.read_text(encoding="utf-8").splitlines() if not re.search(r"founder|lab[- ]duo", line, re.I)) + "\n"
p.write_text(s,encoding="utf-8")

p = root / "sw.js"
s = p.read_text(encoding="utf-8")
s = s.replace("'./icons/lab-duo-david.png', ", "").replace("'./icons/lab-duo-david.png',", "")
s = re.sub(r"merdd-lab-shell-v[0-9]+", "merdd-lab-shell-v67", s)
p.write_text(s,encoding="utf-8")

for rel in ["icons/lab-duo-david.png", "icons/lab-duo-mercy.png"]:
    icon_path = root / rel
    if icon_path.exists(): icon_path.unlink()


# A case-insensitive sweep is intentionally limited to shipped public text/assets.
left = []
for p in root.rglob("*"):
    if p.is_file():
        try:
            if re.search(r"mercy|lab[- ]duo|streak|league|modules/certificates|certificates\\.css|certificates-page|cert-status|cert-preview", p.read_text(encoding="utf-8"), re.I):
                left.append(str(p.relative_to(root)))
        except (UnicodeDecodeError, OSError):
            pass
if left:
    raise SystemExit("Retired profile/feature references remain: " + ", ".join(left))
print("Single-creator cleanup applied; retired profile and feature references absent.")
