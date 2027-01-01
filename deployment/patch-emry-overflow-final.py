#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1])
def append(path,css):
 p=root/path
 if not p.exists(): raise SystemExit('Missing '+path)
 p.write_text(p.read_text(encoding='utf-8')+'\n'+css,encoding='utf-8')
append('emry.css',r"""
/* Title-mark SVG uses its own IDs; keep all orbital layers visible in that instance too. */
.emry-orbit{stroke:#22D3EE}.emry-title-glyph .emry-orbit{stroke:#A78BFA}.emry-title-glyph .emry-core{fill:#22D3EE}.emry-title-glyph .emry-core-halo{fill:rgba(34,211,238,.22)}
""")
append('styles.css',r"""
/* Narrow-screen edge cases and deliberately wide scientific data tables. */
#view-root table{display:block;width:100%;min-width:0;overflow-x:auto;overscroll-behavior-inline:contain;-webkit-overflow-scrolling:touch}
#view-root .periodic-table-scroll{display:block;width:100%;min-width:0;max-width:100%;overflow-x:auto;overscroll-behavior-inline:contain;-webkit-overflow-scrolling:touch}#view-root .periodic-table-grid{width:max-content;min-width:1190px;max-width:none;overflow:visible}
#view-root :is(.pm-table,.pl-table){display:block;width:100%;min-width:0;max-width:100%;overflow-x:auto}
.topbar,.topbar>*{min-width:0;max-width:100%}.topbar{width:100%;box-sizing:border-box}
#view-root :is(.feature-grid,.stat-grid,.tool-grid,.game-grid,.form-grid,.two-col,.three-col){min-width:0;max-width:100%}
#view-root :is(.feature-card,.stat-card,.tool-card,.game-card) :is(h1,h2,h3,p,span,strong){min-width:0;overflow-wrap:anywhere}
#view-root a{max-width:100%}
#view-root :is(.chip,.tag,.badge,.pill){max-width:100%;overflow-wrap:anywhere}
#view-root :is(.feature-card,.tool-card,.game-card):nth-child(6n+1){box-shadow:inset 0 1px 0 rgba(59,130,246,.22)}
#view-root :is(.feature-card,.tool-card,.game-card):nth-child(6n+2){box-shadow:inset 0 1px 0 rgba(34,211,238,.22)}
#view-root :is(.feature-card,.tool-card,.game-card):nth-child(6n+3){box-shadow:inset 0 1px 0 rgba(167,139,250,.24)}
#view-root :is(.feature-card,.tool-card,.game-card):nth-child(6n+4){box-shadow:inset 0 1px 0 rgba(232,121,249,.22)}
#view-root :is(.feature-card,.tool-card,.game-card):nth-child(6n+5){box-shadow:inset 0 1px 0 rgba(245,158,11,.22)}
#view-root :is(.feature-card,.tool-card,.game-card):nth-child(6n){box-shadow:inset 0 1px 0 rgba(16,185,129,.22)}
""")
print('Applied SVG gradient fallback and narrow-screen/table containment refinements')
