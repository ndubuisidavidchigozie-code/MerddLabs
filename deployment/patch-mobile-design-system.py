#!/usr/bin/env python3
from pathlib import Path
import re, sys
root = Path(sys.argv[1])

def read(rel):
    p = root / rel
    if not p.exists(): raise SystemExit("Missing required file: " + rel)
    return p.read_text(encoding="utf-8")

def write(rel, value):
    (root / rel).write_text(value, encoding="utf-8")

# Navigation and feature removals. Preserve the underlying general question bank data
# only where another active feature imports it; remove all user-facing entry points.
p = read("index.html")
p = p.replace('content="merdd labs — a phone-first local learning workspace for David and Mercy."',
              'content="Merdd — an independent STEM learning platform created by David."')
p = p.replace('  <link rel="stylesheet" href="./practice.css">\n', '')
p = p.replace('  <link rel="stylesheet" href="./mistake-bank.css">\n', '')
p = p.replace('  <script defer src="./modules/exam-board-practice.js"></script>\n', '')
p = p.replace('  <script defer src="./modules/mistake-bank.js"></script>\n', '')
p = p.replace('  <script defer src="./modules/practice-center.js"></script>\n', '')
p = p.replace('  <script defer src="./modules/quiz.js"></script>\n', '')
p = p.replace('  <button class="logout-button profile-switch-button" type="button" data-action="profile-switch" aria-label="Switch workspace profile">Switch profile</button>\n', '')
p = p.replace('<button type="button" data-view="about">The Lab Duo</button>', '<button type="button" data-view="about">About Merdd</button>')
p = p.replace('<button type="button" data-view="quiz">Exam practice</button>', '')
p = p.replace('<button type="button" data-view="practice">STEM Practice</button>', '')
p = p.replace('<button type="button" data-view="mistake-bank">Mistake Bank</button>', '')
p = p.replace('<button type="button" data-view="certificates">Certificates</button>', '')
p = p.replace('alt="M+D monogram"', 'alt="Merdd mark"')
# The top bar intentionally has no profile picture.\n# Replace decorative Unicode glyphs with consistent inline SVG icon set.
icons = {
'home': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/></svg>',
'research': '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5"/></svg>',
'study': '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/></svg>',
'play': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 5 10 7-10 7z"/></svg>',
'tools': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.7 6.3a5 5 0 0 0-6.4 6.4L3 18l3 3 5.3-5.3a5 5 0 0 0 6.4-6.4L14 13l-3-3z"/></svg>'
}
for key, svg in icons.items():
    p = re.sub(r'(<button type="button" data-view="' + key + r'" aria-pressed="(?:true|false)">)\s*<span class="nav-icon">.*?</span>',
               r'\1<span class="nav-icon">' + svg + '</span>', p, count=1)
write("index.html", p)

# A single, visually consistent navigation and topbar profile treatment.
styles = read("styles.css")
styles += r"""

/* Merdd mobile shell refinement */
.app-frame { min-height: 100svh; padding-bottom: calc(84px + env(safe-area-inset-bottom)); }
.topbar { min-height: 66px; gap: 10px; padding: 9px clamp(12px, 3vw, 24px); }
.feature-menu-toggle { flex: 0 0 auto; }
.bottom-nav { z-index: 50; display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:clamp(2px,1vw,8px); padding:7px max(8px, env(safe-area-inset-left)) calc(7px + env(safe-area-inset-bottom)) max(8px, env(safe-area-inset-right)); border-top:1px solid rgba(125,145,180,.22); background:rgba(10,14,23,.96); box-shadow:0 -10px 32px rgba(0,0,0,.22); backdrop-filter:blur(18px); -webkit-backdrop-filter:blur(18px); }
.bottom-nav button { position:relative; min-width:0; min-height:56px; padding:6px 2px 5px; gap:4px; border:1px solid transparent; border-radius:14px; color:#9aa9c2; background:transparent; font-size:.68rem; font-weight:650; letter-spacing:.01em; transition:color .18s ease,background .18s ease,border-color .18s ease,transform .18s ease; }
.bottom-nav .nav-icon { width:23px; height:23px; display:grid; place-items:center; }
.bottom-nav .nav-icon svg { width:21px; height:21px; fill:none; stroke:currentColor; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round; }
.bottom-nav button[aria-pressed="true"] { color:#eaf4ff; border-color:rgba(59,130,246,.36); background:linear-gradient(145deg,rgba(59,130,246,.22),rgba(34,211,238,.10)); box-shadow:inset 0 1px 0 rgba(255,255,255,.06); }
.bottom-nav button[aria-pressed="true"]::before { content:""; position:absolute; top:0; left:50%; width:22px; height:2px; border-radius:0 0 3px 3px; transform:translateX(-50%); background:linear-gradient(90deg,#3B82F6,#22D3EE); }
.bottom-nav button:active { transform:scale(.97); }
.bottom-nav button:focus-visible { outline:2px solid #22D3EE; outline-offset:2px; }
@media (min-width:760px) {
  .bottom-nav { left:50%; right:auto; width:min(560px,calc(100% - 32px)); transform:translateX(-50%); border:1px solid rgba(125,145,180,.24); border-bottom:0; border-radius:18px 18px 0 0; }
}
@media (max-width:420px) {
  .topbar { gap:7px; }
  .brand-copy strong { font-size:.95rem; }
  .brand-copy small { max-width:150px; font-size:.62rem; }
  .topbar-profile { width:36px; height:36px; flex-basis:36px; }
  .feature-menu-toggle { padding-inline:9px; }
}
"""
styles += r"""

/* Shared accent language: purposeful color across common surfaces. */
:root{--merdd-blue:#3B82F6;--merdd-cyan:#22D3EE;--merdd-violet:#A78BFA;--merdd-magenta:#E879F9;--merdd-amber:#F59E0B}
#view-root .page-heading .eyebrow,#view-root .section-row .eyebrow{color:var(--merdd-cyan)}
#view-root .hero-card{border-color:rgba(59,130,246,.34);background:radial-gradient(ellipse at 92% 4%,rgba(59,130,246,.17),transparent 46%),linear-gradient(145deg,rgba(21,30,49,.98),rgba(13,19,34,.98))}
#view-root .feature-card{border-color:rgba(125,145,180,.20);background:linear-gradient(145deg,rgba(21,30,49,.96),rgba(13,19,34,.96));transition:border-color .2s ease,transform .2s ease,background .2s ease}
#view-root .feature-card:nth-child(5n+1){border-top:2px solid var(--merdd-blue)}
#view-root .feature-card:nth-child(5n+2){border-top:2px solid var(--merdd-cyan)}
#view-root .feature-card:nth-child(5n+3){border-top:2px solid var(--merdd-violet)}
#view-root .feature-card:nth-child(5n+4){border-top:2px solid var(--merdd-magenta)}
#view-root .feature-card:nth-child(5n){border-top:2px solid var(--merdd-amber)}
#view-root .feature-card:hover{transform:translateY(-2px);border-color:rgba(34,211,238,.42);background:linear-gradient(145deg,rgba(27,39,62,.98),rgba(15,23,42,.98))}
#view-root .feature-icon{display:inline-grid;place-items:center;min-width:38px;min-height:38px;border-radius:12px;color:var(--merdd-blue);background:rgba(59,130,246,.13)}
#view-root .feature-card:nth-child(5n+2) .feature-icon{color:var(--merdd-cyan);background:rgba(34,211,238,.11)}
#view-root .feature-card:nth-child(5n+3) .feature-icon{color:var(--merdd-violet);background:rgba(167,139,250,.12)}
#view-root .feature-card:nth-child(5n+4) .feature-icon{color:var(--merdd-magenta);background:rgba(232,121,249,.11)}
#view-root .feature-card:nth-child(5n) .feature-icon{color:var(--merdd-amber);background:rgba(245,158,11,.11)}
#view-root .stat-card:nth-child(4n+1){border-top:2px solid var(--merdd-blue)}
#view-root .stat-card:nth-child(4n+2){border-top:2px solid var(--merdd-cyan)}
#view-root .stat-card:nth-child(4n+3){border-top:2px solid var(--merdd-violet)}
#view-root .stat-card:nth-child(4n){border-top:2px solid var(--merdd-amber)}
#view-root .btn-primary{background:linear-gradient(110deg,#2563EB,#3B82F6 55%,#22D3EE);border-color:rgba(125,211,252,.38);box-shadow:0 8px 24px rgba(37,99,235,.18)}
#view-root .btn-secondary{border-color:rgba(167,139,250,.34);background:rgba(167,139,250,.09)}
#view-root .tag,#view-root .badge{border-color:rgba(167,139,250,.34);background:rgba(167,139,250,.10)}
#view-root :is(input,textarea,select):focus-visible{outline:2px solid var(--merdd-cyan);outline-offset:2px;border-color:var(--merdd-cyan)}
@media(prefers-reduced-motion:reduce){#view-root .feature-card,#view-root .btn-primary,#view-root .btn-secondary{transition:none}}
"""
write("styles.css", styles)

# Keep Emry in the available work area and make its movement calm and non-blocking.
emry = read("emry.css")
emry += r"""

/* Adaptive assistant control: visible, compact, and respectful of reduced motion. */
.emry-fab { z-index: 40; width:54px; height:54px; touch-action:manipulation; will-change:transform; transition:left .28s cubic-bezier(.2,.75,.25,1),top .28s cubic-bezier(.2,.75,.25,1),opacity .2s ease,filter .2s ease; filter:drop-shadow(0 8px 20px rgba(0,0,0,.28)); }
.emry-fab::before { content:""; position:absolute; inset:-4px; border-radius:50%; border:1px solid rgba(34,211,238,.18); pointer-events:none; }
.emry-fab:hover,.emry-fab:focus-visible { filter:drop-shadow(0 8px 22px rgba(34,211,238,.22)); }
.emry-fab[data-placement="adaptive"] { opacity:.94; }
.emry-fab.is-responding { animation:emry-soft-pulse .58s ease-out; }
@keyframes emry-soft-pulse { 0%{transform:scale(1)} 38%{transform:scale(1.09)} 100%{transform:scale(1)} }
@media (max-width:600px) { .emry-fab { width:48px; height:48px; } }
@media (prefers-reduced-motion:reduce) { .emry-fab,.emry-fab * { animation:none !important; transition:none !important; } }
"""
write("emry.css", emry)

# Give the adaptive positioner a low-cost, throttled re-evaluation when content changes.
pos = read("modules/emry-positioner.js")
if "function observeContentChanges()" not in pos:
    anchor = "  function initialize() {"
    addition = r"""  function observeContentChanges() {
    if (!root || !window.MutationObserver) return;
    var queued = false;
    observer = new MutationObserver(function () {
      if (queued) return;
      queued = true;
      window.requestAnimationFrame(function () { queued = false; schedule(); });
    });
    observer.observe(root, {childList:true,subtree:true,attributes:true,attributeFilter:['hidden','class','style','aria-expanded']});
  }

"""
    if anchor not in pos: raise SystemExit("Emry positioner initialize anchor changed")
    pos = pos.replace(anchor, addition + anchor, 1)
    pos = pos.replace("  function initialize() {\n    if (!button || !root) return;",
                      "  function initialize() {\n    if (!button || !root) return;\n    observeContentChanges();", 1)
write("modules/emry-positioner.js", pos)

# Remove the retired practice and mistake-bank modules/styles from the published asset set.
for rel in ["modules/exam-board-practice.js", "modules/mistake-bank.js", "modules/practice-center.js", "modules/quiz.js",
            "practice.css", "mistake-bank.css"]:
    target = root / rel
    if target.exists(): target.unlink()

# Keep service worker from caching removed modules; bump cache to force clients to refresh.
sw = read("sw.js")
for asset in ["./practice.css", "./mistake-bank.css", "./modules/exam-board-practice.js",
              "./modules/mistake-bank.js", "./modules/practice-center.js", "./modules/question-bank.js"]:
    sw = sw.replace("'" + asset + "', ", "").replace("'" + asset + "',", "")
    sw = sw.replace('"' + asset + '", ', "").replace('"' + asset + '",', "")
sw = re.sub(r"merdd-lab-shell-v\d+", "merdd-lab-shell-v68", sw)
write("sw.js", sw)

# Ensure no old routes are advertised by the main feature menu/home registry.
for rel in ["modules/home.js", "modules/error-boundaries.js"]:
    s = read(rel)
    s = s.replace("DAVID &amp; MERCY · STEM WORKSPACE", "DAVID · STEM WORKSPACE")
    s = s.replace("The Lab Duo", "About Merdd").replace("The Lab Duo", "About Merdd")
    s = s.replace("Meet David and Mercy, and explore the Theoretical Vault.",
                  "Explore Merdd and the Theoretical Vault.")
    s = s.replace("Exam practice", "Question archive")
    s = s.replace('<button class="feature-card card" type="button" data-view="quiz"><span class="feature-icon">▣</span><strong>Exam practice</strong><span class="small-note">Source-cited questions; no invented past-paper years.</span></button>', '')
    s = s.replace('<button class="feature-card card" type="button" data-view="about"><span class="feature-icon">∴</span><strong>The Lab Duo</strong><span class="small-note">Meet David and Mercy, and explore the Theoretical Vault.</span></button>', '<button class="feature-card card" type="button" data-view="about"><span class="feature-icon">∴</span><strong>About Merdd</strong><span class="small-note">Explore Merdd and the Theoretical Vault.</span></button>')
    write(rel, s)

# Remove remaining cross-links into retired practice routes from active screens.
for rel in ["modules/games.js", "modules/study.js", "modules/chemistry-toolkit-ui.js"]:
    s = read(rel)
    s = re.sub(r'<button[^>]*data-view="(?:quiz|practice|mistake-bank)"[^>]*>.*?</button>', '', s, flags=re.S)
    s = s.replace("Mistake Bank follow-up", "Revision follow-up")
    s = s.replace("Open Mistake Bank", "Review saved study notes")
    s = s.replace("Back to Mistake Bank", "Back to study")
    write(rel, s)

# Syntax and structural guardrails.
html = read("index.html")
for forbidden in ['data-view="practice"', 'data-view="mistake-bank"', 'data-view="quiz"',
                  'modules/exam-board-practice.js', 'modules/mistake-bank.js', 'modules/practice-center.js',
                  'data-view="certificates"']:
    if forbidden in html: raise SystemExit("Retired feature still referenced by index: " + forbidden)
if 'class="topbar-profile"' in html or 'lab-duo-david.png' in html: raise SystemExit("Topbar profile picture must remain removed")
if html.count('class="bottom-nav"') != 1: raise SystemExit("Bottom navigation structure changed")
if "observeContentChanges();" not in read("modules/emry-positioner.js"):
    raise SystemExit("Adaptive Emry observer was not installed")
print("Applied Merdd mobile shell, navigation, adaptive Emry and feature cleanup")


# The former Research destination is now a creation/publishing workspace.
# Keep its route ID stable for existing app navigation, but change its visible identity.
p = read("index.html")
old_nav = '<button type="button" data-view="research" aria-pressed="false"><span class="nav-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5"/></svg></span><span>Research</span></button>'
new_nav = '<button type="button" data-view="research" aria-pressed="false"><span class="nav-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg></span><span>Publish</span></button>'
if old_nav in p:
    p = p.replace(old_nav, new_nav, 1)
else:
    p, nav_count = re.subn(r'(<button type="button" data-view="research" aria-pressed="false">).*?(</button>)',
        r'\1<span class="nav-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg></span><span>Publish</span>\2', p, count=1, flags=re.S)
    if nav_count != 1: raise SystemExit("Could not rename Research navigation item to Publish")
write("index.html", p)
