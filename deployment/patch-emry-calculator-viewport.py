#!/usr/bin/env python3
"""Restore the original Emry magnifying-glass clock mark and fit calculator to mobile viewport."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
index = root / "index.html"
finder = root / "modules" / "research-finder.js"
emry_css = root / "emry.css"
calc_css = root / "calculator.css"

for p in (index, finder, emry_css, calc_css):
    if not p.exists():
        raise SystemExit(f"Missing required file: {p}")

floating_svg = """<svg class="emry-mark" viewBox="0 0 56 56" aria-hidden="true" focusable="false">
  <defs>
    <linearGradient id="emry-lens-light" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#8be9ff" />
      <stop offset=".55" stop-color="#44caff" />
      <stop offset="1" stop-color="#6c8dff" />
    </linearGradient>
  </defs>
  <path class="emry-handle" d="M34.5 34.5 47 47" />
  <circle class="emry-lens" cx="22" cy="22" r="15.5" />
  <path class="emry-hand-hour" d="M22 22 28.0 26.2" />
  <path class="emry-hand-minute" d="M22 22 30.5 15.8" />
  <circle class="emry-pivot" cx="22" cy="22" r="1.8" />
</svg>"""
title_svg = """<svg class="emry-title-glyph" viewBox="0 0 56 56" aria-hidden="true" focusable="false"><defs><linearGradient id="emry-title-lens-light" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8be9ff"/><stop offset=".55" stop-color="#44caff"/><stop offset="1" stop-color="#6c8dff"/></linearGradient></defs><path class="emry-handle" d="M34.5 34.5 47 47"/><circle class="emry-lens" cx="22" cy="22" r="15.5"/><path class="emry-hand-hour" d="M22 22 28.0 26.2"/><path class="emry-hand-minute" d="M22 22 30.5 15.8"/><circle class="emry-pivot" cx="22" cy="22" r="1.8"/></svg>"""

html = index.read_text(encoding="utf-8")
html, n = re.subn(r'<svg class="emry-mark"[^>]*>.*?</svg>', lambda _: floating_svg, html, count=1, flags=re.S)
if n != 1:
    raise SystemExit("Could not identify the floating Emry mark for restoration.")
index.write_text(html, encoding="utf-8")

js = finder.read_text(encoding="utf-8")
js, n = re.subn(r"return '<svg class=\"emry-title-glyph\".*?</svg>';", lambda _: "return '" + title_svg + "';", js, count=1, flags=re.S)
if n != 1:
    raise SystemExit("Could not identify the Emry research heading mark for restoration.")
finder.write_text(js, encoding="utf-8")

emry_overrides = r"""
/* Emry identity restoration: magnifying glass with clock hands. Keep existing motion timing intact. */
.emry-mark .emry-orbit,
.emry-mark .emry-aura,
.emry-mark .emry-core,
.emry-mark .emry-core-halo,
.emry-mark .emry-core-glint,
.emry-mark .emry-satellite,
.emry-mark .emry-spark,
.emry-title-glyph .emry-orbit,
.emry-title-glyph .emry-aura,
.emry-title-glyph .emry-core,
.emry-title-glyph .emry-core-halo,
.emry-title-glyph .emry-core-glint,
.emry-title-glyph .emry-satellite,
.emry-title-glyph .emry-spark { display:none !important; }
.emry-fab .emry-mark .emry-lens.emry-lens.emry-lens,
.emry-title .emry-title-glyph .emry-lens.emry-lens.emry-lens { display:initial !important; fill:none; stroke:url(#emry-lens-light); stroke-width:2.5; }
.emry-fab .emry-mark .emry-handle.emry-handle.emry-handle,
.emry-title .emry-title-glyph .emry-handle.emry-handle.emry-handle { display:initial !important; fill:none; stroke:url(#emry-lens-light); stroke-width:5.4; stroke-linecap:round; }
.emry-title .emry-title-glyph .emry-lens.emry-lens.emry-lens,
.emry-title .emry-title-glyph .emry-handle.emry-handle.emry-handle { stroke:url(#emry-title-lens-light); }
.emry-fab .emry-mark .emry-hand-hour.emry-hand-hour.emry-hand-hour,
.emry-fab .emry-mark .emry-hand-minute.emry-hand-minute.emry-hand-minute,
.emry-title .emry-title-glyph .emry-hand-hour.emry-hand-hour.emry-hand-hour,
.emry-title .emry-title-glyph .emry-hand-minute.emry-hand-minute.emry-hand-minute { display:initial !important; fill:none; stroke:#c6f8ff; stroke-linecap:round; stroke-width:2.1; transform:none !important; animation:none !important; }
.emry-fab .emry-mark .emry-hand-minute.emry-hand-minute.emry-hand-minute,
.emry-title .emry-title-glyph .emry-hand-minute.emry-hand-minute.emry-hand-minute { stroke:#8eeaff; stroke-width:1.8; }
.emry-fab .emry-mark .emry-pivot.emry-pivot.emry-pivot,
.emry-title .emry-title-glyph .emry-pivot.emry-pivot.emry-pivot { display:initial !important; fill:#d6fbff; }
"""
emry_css.write_text(emry_css.read_text(encoding="utf-8") + "\n" + emry_overrides, encoding="utf-8")

calculator_overrides = r"""
/* Mobile calculator: fit the complete keypad inside the app viewport. System bars and app navigation stay visible. */
@media (max-width: 600px) {
  .view-root-tools-calculator { width:100%; min-height:0; padding:0 6px 0; }
  .view-root-tools-calculator .tools-workspace.calculator-fullscreen {
    display:flex; flex-direction:column; min-height:0; height:calc(100dvh - 190px);
    max-height:calc(100dvh - 190px); overflow:hidden;
  }
  .view-root-tools-calculator .page-heading,
  .view-root-tools-calculator .calc-tool-tabs { display:none !important; }
  .view-root-tools-calculator .calculator-device {
    box-sizing:border-box; display:flex; width:100%; max-width:none; height:100%; min-height:0;
    max-height:100%; flex:1 1 auto; flex-direction:column; gap:4px; margin:0; padding:6px;
    overflow:hidden; border-radius:13px;
  }
  .view-root-tools-calculator .calculator-brand { min-height:28px; flex:0 0 28px; margin:0; padding:2px 7px; }
  .view-root-tools-calculator .calculator-brand > strong { font-size:.82rem; }
  .view-root-tools-calculator .calculator-brand > span { font-size:.65rem; }
  .view-root-tools-calculator .calculator-brand > span small { font-size:.58rem; }
  .view-root-tools-calculator .calc-lcd {
    min-height:0; max-height:clamp(76px, 15dvh, 112px); flex:0 0 auto; margin:0; padding:5px 8px;
  }
  .view-root-tools-calculator .calc-status { min-height:16px; font-size:.62rem; }
  .view-root-tools-calculator .calc-display { min-height:clamp(28px, 5dvh, 42px); max-height:clamp(34px, 6dvh, 52px); font-size:clamp(1rem, 4vw, 1.28rem); }
  .view-root-tools-calculator .calc-result { min-height:18px; padding-top:0; font-size:clamp(.88rem, 3.6vw, 1.08rem); }
  .view-root-tools-calculator .calc-keypad {
    display:grid; grid-template-rows:repeat(10, minmax(0, 1fr)); gap:clamp(2px, .55dvh, 5px);
    min-height:0; flex:1 1 auto; overflow:hidden;
  }
  .view-root-tools-calculator .calc-top-row,
  .view-root-tools-calculator .calc-nav-layout,
  .view-root-tools-calculator .calc-row { min-height:0; gap:clamp(2px, .55dvh, 5px); }
  .view-root-tools-calculator .calc-nav-layout { grid-template-columns:minmax(0, 1fr) minmax(104px, 1.5fr) minmax(0, 1fr); }
  .view-root-tools-calculator .calc-edge-stack { min-height:0; gap:3px; }
  .view-root-tools-calculator .calc-nav-pad { grid-template-columns:repeat(3, minmax(0, 1fr)); grid-template-rows:repeat(3, minmax(0, 1fr)); gap:1px; padding:2px; border-radius:12px; }
  .view-root-tools-calculator .calc-key,
  .view-root-tools-calculator .calc-memory .calc-key,
  .view-root-tools-calculator .calc-number-row .calc-key,
  .view-root-tools-calculator .calc-bottom-row .calc-key,
  .view-root-tools-calculator .calc-nav-pad .calc-key {
    box-sizing:border-box; width:100%; min-height:0 !important; height:100%; padding:1px;
    border-radius:7px; font-size:clamp(.56rem, 2.35vw, .78rem); line-height:1;
  }
  .view-root-tools-calculator .calc-number-row .calc-key { font-size:clamp(.82rem, 3.5vw, 1.12rem); }
  .view-root-tools-calculator .calc-nav-pad .calc-key { font-size:clamp(.62rem, 2.4vw, .78rem); }
  .view-root-tools-calculator .calc-history { flex:0 0 auto; margin:0; }
  .view-root-tools-calculator .calc-history summary { min-height:24px; padding:4px 2px; font-size:.68rem; }
  .view-root-tools-calculator .calc-device-note,
  .view-root-tools-calculator .calc-help,
  .view-root-tools-calculator .calc-integral { display:none !important; }
}
@media (max-width: 380px) {
  .view-root-tools-calculator .calculator-device { padding:4px; }
  .view-root-tools-calculator .calc-nav-layout { grid-template-columns:minmax(0, 1fr) minmax(96px, 1.45fr) minmax(0, 1fr); gap:2px; }
}
"""
calc_css.write_text(calc_css.read_text(encoding="utf-8") + "\n" + calculator_overrides, encoding="utf-8")

# Structural guards: app/system navigation must not be hidden and no global motion rules are introduced.
final_html = index.read_text(encoding="utf-8")
final_finder = finder.read_text(encoding="utf-8")
final_emry = emry_css.read_text(encoding="utf-8")
final_calc = calc_css.read_text(encoding="utf-8")
if "emry-hand-hour" not in final_html or "emry-hand-minute" not in final_html:
    raise SystemExit("Emry clock hands are missing after restoration.")
if "emry-hand-hour" not in final_finder or "emry-hand-minute" not in final_finder:
    raise SystemExit("Emry research heading clock hands are missing after restoration.")
if ".bottom-nav" in calculator_overrides or "display:none" in calculator_overrides and ".bottom-nav" in calculator_overrides:
    raise SystemExit("Calculator patch must not hide application navigation.")
if "animation-duration" in calculator_overrides or "transition-duration" in calculator_overrides:
    raise SystemExit("Calculator patch must not alter global animation or transition timing.")
print("Restored Emry magnifier-clock mark and applied mobile calculator viewport fit; navigation and global motion rules preserved.")
