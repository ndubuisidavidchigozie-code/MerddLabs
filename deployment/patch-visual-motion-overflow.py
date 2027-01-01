#!/usr/bin/env python3
from pathlib import Path
import re,sys
root=Path(sys.argv[1])
def get(p):
 f=root/p
 if not f.exists(): raise SystemExit('Missing '+p)
 return f.read_text(encoding='utf-8')
def put(p,s): (root/p).write_text(s,encoding='utf-8')
svg='''<svg class="emry-mark" viewBox="0 0 64 64" aria-hidden="true" focusable="false"><circle class="emry-aura" cx="32" cy="32" r="25" style="fill:#10283D;stroke:#22D3EE;stroke-opacity:.45;stroke-width:1"/><g class="emry-orbit emry-orbit-a"><ellipse cx="32" cy="32" rx="25" ry="11" style="fill:none;stroke:#22D3EE;stroke-width:2"/></g><g class="emry-orbit emry-orbit-b"><ellipse cx="32" cy="32" rx="22" ry="9" style="fill:none;stroke:#C084FC;stroke-width:1.8;stroke-dasharray:3 4"/></g><circle class="emry-core-halo" cx="32" cy="32" r="16" style="fill:#3B82F6;fill-opacity:.25"/><circle class="emry-core" cx="32" cy="32" r="8.2" style="fill:#22D3EE;stroke:#E0F2FE;stroke-width:1.2"/><circle class="emry-core-glint" cx="29.2" cy="28.8" r="2.1" style="fill:#FFFFFF"/><circle class="emry-satellite emry-satellite-a" cx="8" cy="29" r="3.2" style="fill:#FDE68A;stroke:#F59E0B;stroke-width:1"/><circle class="emry-satellite emry-satellite-b" cx="50" cy="12" r="2.5" style="fill:#E879F9;stroke:#F5D0FE;stroke-width:1"/><path class="emry-spark emry-spark-a" d="M49 43v7m-3.5-3.5h7" style="fill:none;stroke:#FDE68A;stroke-width:1.8;stroke-linecap:round"/><path class="emry-spark emry-spark-b" d="M15 12v5m-2.5-2.5h5" style="fill:none;stroke:#A78BFA;stroke-width:1.8;stroke-linecap:round"/></svg>'''
html=get('index.html'); html,n=re.subn(r'<svg class="emry-mark" viewBox="0 0 56 56".*?</svg>',svg,html,count=1,flags=re.S)
if n!=1: raise SystemExit('Floating Emry SVG not found')
put('index.html',html)
finder=get('modules/research-finder.js')
pattern=r"return '<svg class=\"emry-title-glyph\".*?</svg>';"
replacement='''return '<svg class="emry-title-glyph" viewBox="0 0 64 64" aria-hidden="true" focusable="false"><circle class="emry-aura" cx="32" cy="32" r="25" style="fill:#10283D;stroke:#22D3EE;stroke-opacity:.45;stroke-width:1"/><g class="emry-orbit emry-orbit-a"><ellipse cx="32" cy="32" rx="25" ry="11" style="fill:none;stroke:#22D3EE;stroke-width:2"/></g><g class="emry-orbit emry-orbit-b"><ellipse cx="32" cy="32" rx="22" ry="9" style="fill:none;stroke:#C084FC;stroke-width:1.8;stroke-dasharray:3 4"/></g><circle class="emry-core-halo" cx="32" cy="32" r="16" style="fill:#3B82F6;fill-opacity:.25"/><circle class="emry-core" cx="32" cy="32" r="8.2" style="fill:#22D3EE;stroke:#E0F2FE;stroke-width:1.2"/><circle class="emry-core-glint" cx="29.2" cy="28.8" r="2.1" style="fill:#FFFFFF"/><circle class="emry-satellite emry-satellite-a" cx="8" cy="29" r="3.2" style="fill:#FDE68A;stroke:#F59E0B;stroke-width:1"/><circle class="emry-satellite emry-satellite-b" cx="50" cy="12" r="2.5" style="fill:#E879F9;stroke:#F5D0FE;stroke-width:1"/><path class="emry-spark emry-spark-a" d="M49 43v7m-3.5-3.5h7" style="fill:none;stroke:#FDE68A;stroke-width:1.8;stroke-linecap:round"/><path class="emry-spark emry-spark-b" d="M15 12v5m-2.5-2.5h5" style="fill:none;stroke:#A78BFA;stroke-width:1.8;stroke-linecap:round"/></svg>';'''
finder,n=re.subn(pattern,replacement,finder,count=1,flags=re.S)
if n!=1: raise SystemExit('Emry title SVG factory not found')
put('modules/research-finder.js',finder)
emry=get('emry.css')
emry += r"""
/* Original Emry research-orbit mark and layered, responsive character motion. */
.emry-fab{width:58px;height:58px;border-radius:50%;background:radial-gradient(circle at 34% 24%,rgba(34,211,238,.18),rgba(59,130,246,.12) 48%,rgba(167,139,250,.10));border:1px solid rgba(125,211,252,.36);box-shadow:0 10px 28px rgba(0,0,0,.32),inset 0 1px 0 rgba(255,255,255,.13);transition:transform 460ms cubic-bezier(.2,.85,.25,1),background 240ms ease,border-color 240ms ease,box-shadow 240ms ease}
.emry-mark{width:50px;height:50px;overflow:visible;filter:drop-shadow(0 3px 9px rgba(34,211,238,.22));animation:emry-presence 4.8s cubic-bezier(.37,0,.25,1) infinite}
.emry-aura{fill:rgba(59,130,246,.07);stroke:rgba(34,211,238,.18);stroke-width:.8;transform-origin:32px 32px;animation:emry-aura-breathe 3.8s ease-in-out infinite}
.emry-orbit{fill:none;stroke:url(#emry-orbit-gradient);stroke-width:1.65;stroke-linecap:round;transform-origin:32px 32px}
.emry-orbit-a{opacity:.92;animation:emry-orbit-spin 8s linear infinite}.emry-orbit-b{opacity:.62;stroke-dasharray:3 4;animation:emry-orbit-reverse 11s linear infinite}
.emry-core-halo{fill:url(#emry-core-gradient);opacity:.17;transform-origin:32px 32px;animation:emry-core-breathe 2.8s cubic-bezier(.4,0,.2,1) infinite}
.emry-core{fill:url(#emry-core-gradient);stroke:rgba(224,242,254,.8);stroke-width:.8;transform-origin:32px 32px;animation:emry-core-react 3.6s cubic-bezier(.34,1.56,.64,1) infinite}
.emry-core-glint{fill:#fff;opacity:.88;animation:emry-glint 3.6s ease-in-out infinite}
.emry-satellite{fill:#E0F2FE;stroke:#22D3EE;stroke-width:1;transform-box:fill-box;transform-origin:center}.emry-satellite-a{animation:emry-satellite-pulse 2.4s ease-in-out infinite}.emry-satellite-b{fill:#E879F9;stroke:#F5D0FE;animation:emry-satellite-pulse 3s ease-in-out .4s infinite}
.emry-spark{fill:none;stroke:#FDE68A;stroke-width:1.5;stroke-linecap:round;transform-origin:center;animation:emry-spark-twinkle 2.6s ease-in-out infinite}.emry-spark-b{stroke:#A78BFA;animation-delay:1.1s}
.emry-fab:hover,.emry-fab:focus-visible,.emry-fab.is-active{border-color:rgba(34,211,238,.78);background:radial-gradient(circle at 35% 25%,rgba(34,211,238,.26),rgba(59,130,246,.2) 50%,rgba(167,139,250,.18));box-shadow:0 12px 34px rgba(34,211,238,.18),0 8px 24px rgba(0,0,0,.32),inset 0 1px 0 rgba(255,255,255,.18)}
.emry-fab:hover .emry-mark,.emry-fab:focus-visible .emry-mark,.emry-fab.is-active .emry-mark{filter:drop-shadow(0 0 9px rgba(34,211,238,.42))}.emry-fab:active .emry-core,.emry-fab.is-responding .emry-core{animation:emry-core-pop 620ms cubic-bezier(.16,1,.3,1)}
.emry-title-glyph{width:52px;height:52px;flex:0 0 52px;filter:drop-shadow(0 4px 12px rgba(34,211,238,.18))}.emry-title-glyph .emry-orbit-a{animation-duration:12s}.emry-title-glyph .emry-orbit-b{animation-duration:15s}
@keyframes emry-presence{0%,100%{transform:translate3d(0,0,0) rotate(-2deg)}35%{transform:translate3d(0,-2.8px,0) rotate(1.5deg)}68%{transform:translate3d(0,-1px,0) rotate(-.5deg)}}
@keyframes emry-aura-breathe{0%,100%{opacity:.52;transform:scale(.96)}50%{opacity:1;transform:scale(1.06)}}@keyframes emry-orbit-spin{to{transform:rotate(360deg)}}@keyframes emry-orbit-reverse{to{transform:rotate(-360deg)}}@keyframes emry-core-breathe{0%,100%{opacity:.14;transform:scale(.88)}50%{opacity:.28;transform:scale(1.14)}}@keyframes emry-core-react{0%,100%{transform:scale(1)}46%{transform:scale(1.07)}58%{transform:scale(.98)}}@keyframes emry-glint{0%,100%{opacity:.7;transform:translate(0,0)}50%{opacity:1;transform:translate(-.6px,-.5px)}}@keyframes emry-satellite-pulse{0%,100%{transform:scale(.82);opacity:.72}50%{transform:scale(1.18);opacity:1}}@keyframes emry-spark-twinkle{0%,100%{opacity:.28;transform:scale(.72) rotate(0)}45%{opacity:1;transform:scale(1.12) rotate(45deg)}}@keyframes emry-core-pop{0%{transform:scale(1)}36%{transform:scale(1.28)}64%{transform:scale(.88)}82%{transform:scale(1.06)}100%{transform:scale(1)}}
@media(max-width:420px){.emry-fab{width:50px;height:50px}.emry-mark{width:44px;height:44px}}
@media(prefers-reduced-motion:reduce){.emry-fab,.emry-mark,.emry-mark *,.emry-title-glyph,.emry-title-glyph *{animation:none!important;transition:none!important}}
.emry-lens,.emry-handle,.emry-hand-hour,.emry-hand-minute,.emry-pivot{display:none!important}
"""
emry=emry.replace('transition: transform 640ms cubic-bezier(.22, 1, .36, 1);','transition: transform 460ms cubic-bezier(.2,.85,.25,1);')
put('emry.css',emry)
styles=get('styles.css')
styles += r"""
/* Global phone-width containment: constrain intrinsic children without shrinking scrollable data. */
html{width:100%;max-width:100%;overflow-x:clip;overscroll-behavior-x:none}body{width:100%;max-width:100%;min-width:0;overflow-x:clip}*,*::before,*::after{box-sizing:border-box}
#view-root,.view-root,.app-frame,.app-shell,.page-shell,.workspace,.workspace-shell{width:100%;max-width:100%;min-width:0}#view-root{overflow-x:clip}
#view-root :is(section,article,aside,header,footer,main,nav,div,form,fieldset,details,summary){min-width:0}
#view-root :is(img,video,canvas,iframe,svg,object,embed){max-width:100%}#view-root img,#view-root video,#view-root canvas,#view-root iframe{height:auto}
#view-root :is(p,h1,h2,h3,h4,li,label,button,a,small,strong,span){overflow-wrap:anywhere}#view-root :is(input,textarea,select,button){max-width:100%;min-width:0}
#view-root :is(.grid,.feature-grid,.stat-grid,.tool-grid,.game-grid,.form-grid,.two-col,.three-col,.panel-grid){grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr))}
#view-root :is(.row,.toolbar,.action-row,.button-row,.control-row,.section-heading){flex-wrap:wrap;min-width:0;max-width:100%}
#view-root :is(.table-wrap,.table-scroll,.table-container,.data-table-wrap,.pm-table-wrap,.pl-table-wrap,.scroll-x,.horizontal-scroll){display:block;width:100%;max-width:100%;overflow-x:auto;overscroll-behavior-inline:contain;-webkit-overflow-scrolling:touch}
#view-root table{max-width:100%;border-collapse:collapse}#view-root pre,#view-root code{max-width:100%;white-space:pre-wrap;overflow-wrap:anywhere}
#view-root :is(.chart-container,.graph-container,.canvas-wrap,.sim-visual,.board-canvas-frame,.map-container,.maplibregl-map){width:100%;max-width:100%;min-width:0}
#view-root :is(.card,.panel,.hero-card,.feature-card,.tool-card,.game-card,.modal-card){max-width:100%;min-width:0;overflow-wrap:anywhere}
.sync-ribbon{width:100%;max-width:100%;min-width:0;flex-wrap:wrap;gap:6px 8px;padding-inline:clamp(10px,4vw,24px)}.sync-ribbon #sync-status{min-width:0;overflow-wrap:anywhere}
@media(max-width:480px){.view-root{padding-inline:clamp(10px,3.5vw,16px)}.feature-grid,.stat-grid,.tool-grid,.game-grid,.form-grid.two-col,.two-col{grid-template-columns:minmax(0,1fr)}.bottom-nav{grid-template-columns:repeat(5,minmax(0,1fr));padding-inline:max(4px,env(safe-area-inset-left)) max(4px,env(safe-area-inset-right))}.bottom-nav button{min-width:0;padding-inline:1px;font-size:clamp(.59rem,2.4vw,.69rem)}.feature-menu{left:8px;right:8px;width:auto;max-width:calc(100% - 16px)}.modal-backdrop{padding:8px}.modal-card{width:100%;max-width:100%;padding:clamp(12px,4vw,20px)}}
@supports not (overflow:clip){html,body{overflow-x:hidden}}
"""
put('styles.css',styles)
if 'emry-lens' in get('index.html') or 'M34.5 34.5 47 47' in get('modules/research-finder.js'):raise SystemExit('Legacy Emry magnifier remains')
if 'overflow-x:clip' not in get('styles.css'):raise SystemExit('Overflow guard missing')
print('Applied Emry orbital identity, layered motion and mobile overflow containment')
