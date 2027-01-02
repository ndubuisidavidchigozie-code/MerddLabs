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
/* Mobile calculator: target the real calculator-screen wrapper emitted by the Tools view patch. */
@media (max-width: 600px) {
  .calculator-screen {
    box-sizing:border-box; display:flex !important; flex:1 1 auto;
    flex-direction:column; width:100%; height:calc(100dvh - 176px);
    min-height:0; max-height:calc(100dvh - 176px); overflow:hidden; margin:0; padding:4px;
  }
  .calculator-screen > .calculator-device {
    box-sizing:border-box; display:flex; flex:1 1 auto; flex-direction:column;
    width:100%; max-width:none; height:100%; min-height:0; max-height:100%;
    margin:0; padding:clamp(4px,1.2vw,8px); gap:clamp(3px,.65vh,6px); overflow:hidden;
  }
  .calculator-screen .calculator-brand { flex:0 0 auto; min-height:28px; margin:0; }
  .calculator-screen .calc-lcd {
    box-sizing:border-box; flex:0 0 auto; min-height:74px;
    max-height:clamp(78px,16vh,120px); margin:0; overflow:hidden;
  }
  .calculator-screen .calc-display { min-height:32px; max-height:58px; }
  .calculator-screen .calc-keypad {
    display:flex; flex:1 1 auto; flex-direction:column;
    min-height:0; width:100%; gap:clamp(2px,.5vh,5px); overflow:hidden;
  }
  .calculator-screen .calc-keypad > * {
    box-sizing:border-box; display:flex; flex:1 1 0; min-height:0; width:100%;
    gap:clamp(2px,.5vh,5px);
  }
  .calculator-screen .calc-key,
  .calculator-screen .calc-keypad button {
    box-sizing:border-box; flex:1 1 0; min-width:0; min-height:0 !important;
    width:100%; height:100%; padding:1px 2px;
    font-size:clamp(.68rem,2.7vw,.95rem); line-height:1.05;
  }
  .calculator-screen .calc-history { flex:0 0 auto; margin:0; }
  .calculator-screen .calc-history summary { min-height:22px; padding:2px; }
}
@media (max-width: 380px) {
  .calculator-screen { height:calc(100dvh - 168px); max-height:calc(100dvh - 168px); padding:2px; }
  .calculator-screen > .calculator-device { padding:3px; gap:3px; }
  .calculator-screen .calc-keypad,
  .calculator-screen .calc-keypad > * { gap:2px; }
  .calculator-screen .calc-key,
  .calculator-screen .calc-keypad button { font-size:clamp(.64rem,2.8vw,.86rem); }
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
