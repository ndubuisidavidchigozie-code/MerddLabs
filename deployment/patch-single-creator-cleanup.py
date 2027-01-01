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

# A case-insensitive sweep is intentionally limited to shipped public text/assets.
left = []
for p in root.rglob("*"):
    if p.is_file():
        try:
            if re.search(r"mercy|streak|league", p.read_text(encoding="utf-8"), re.I):
                left.append(str(p.relative_to(root)))
        except (UnicodeDecodeError, OSError):
            pass
if left:
    raise SystemExit("Retired profile/feature references remain: " + ", ".join(left))
print("Single-creator cleanup applied; retired profile and feature references absent.")
