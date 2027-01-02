#!/usr/bin/env python3
"""Make Tools a directory and open the original scientific calculator as a dedicated viewport."""
from pathlib import Path
import re, sys

root = Path(sys.argv[1])
tools = root / 'modules' / 'tools.js'
css = root / 'calculator.css'
if not tools.exists() or not css.exists():
    raise SystemExit('Missing Tools module or calculator stylesheet')
s = tools.read_text(encoding='utf-8')
start = s.index('  M.views.tools=function(){')
end = s.index("  actions['tools-tab']=", start)
replacement = r'''  M.views.tools=function(){
    var tab=M.toolsTab||'dashboard';
    function card(title,desc,icon,action,view){
      var attrs=action?'data-action="'+action+'" data-tab="'+view+'"':'data-view="'+view+'"';
      return '<button type="button" class="tool-launch-card" '+attrs+'><span class="tool-launch-icon" aria-hidden="true">'+icon+'</span><span class="tool-launch-copy"><strong>'+title+'</strong><small>'+desc+'</small></span><span class="tool-launch-arrow" aria-hidden="true">›</span></button>';
    }
    if(tab==='dashboard'){
      return '<div class="tools-workspace tools-directory"><div class="page-heading"><p class="eyebrow">MERDD LABS</p><h1>Tools</h1><p class="muted">Choose a scientific tool or learning lab to open.</p></div><section class="tool-directory-group"><p class="eyebrow">SCIENTIFIC TOOLS</p><div class="tool-launch-grid">'+
        card('Scientific Calculator','Advanced calculations and functions','⌗','open-calculator','calc')+
        card('Statistics','Mean, median, mode and range','Σ','tools-tab','stats')+
        card('Formula Solvers','Physics and mathematics formulas','ƒ','tools-tab','solvers')+
        card('Unit Converter','Convert common scientific units','⇄','tools-tab','convert')+
        card('Scientific Tools','Additional calculation utilities','⚙','tools-tab','science')+
        '</div></section><section class="tool-directory-group"><p class="eyebrow">LEARNING LABS</p><div class="tool-launch-grid">'+
        card('Anatomy Lab','Explore human biology and body systems','✚',null,'anatomy')+
        card('Graphing Lab','Plot and analyse mathematical functions','⌁',null,'graphs')+
        card('Geometry Lab','Explore geometric constructions','△',null,'geometry')+
        card('Chemistry Lab','Explore chemistry tools and concepts','⚗',null,'chemistry')+
        card('Physics Simulations','Interactive physics experiments','◉',null,'simulations')+
        card('Nigeria & Africa Map','Explore geography and map data','⌖',null,'maps')+
        '</div></section></div>';
    }
    if(tab==='calc'){
      return '<div class="tools-workspace calculator-screen"><section class="calculator-device" aria-label="Scientific calculator"><div class="calculator-brand"><strong>MERDD</strong><span>SCIENTIFIC CALCULATOR<small>DEG · RAD · MATH</small></span></div><div class="calc-lcd"><div class="calc-status"><span>'+(M.calcDegrees?'DEG':'RAD')+'</span><span>'+(M.calcHyp?'HYP':'NORM')+'</span><span>MERDD</span></div><label class="sr-only" for="calc-input">Calculator expression</label><textarea id="calc-input" class="calc-display" rows="2" inputmode="decimal" maxlength="120" aria-label="Calculator expression">'+M.escape(M.calcExpression||'')+'</textarea><div id="calc-result" class="calc-result" aria-live="polite">'+M.escape(M.calcResult||'Enter an expression or use the keys.')+'</div></div><div class="calc-keypad">'+calcKeypadMarkup()+'</div><details class="calc-history"><summary>Calculator help & history</summary><p class="small-note">Use parentheses for functions, such as sin(30). MODE switches degrees/radians. Results are calculated locally.</p></details></section></div>';
    }
    var tabs='<div class="row" role="tablist"><button class="filter-chip" data-action="tools-tab" data-tab="dashboard">All tools</button><button class="filter-chip" data-action="tools-tab" data-tab="stats" aria-pressed="'+(tab==='stats')+'">Statistics</button><button class="filter-chip" data-action="tools-tab" data-tab="solvers" aria-pressed="'+(tab==='solvers')+'">Formula solvers</button><button class="filter-chip" data-action="tools-tab" data-tab="convert" aria-pressed="'+(tab==='convert')+'">Unit converter</button><button class="filter-chip" data-action="tools-tab" data-tab="science" aria-pressed="'+(tab==='science')+'">Scientific tools</button></div>';
    var body='';
    if(tab==='stats')body='<section class="card card-pad stack"><p class="eyebrow">QUICK STATISTICS</p><h2>Mean · Median · Mode · Range</h2><label class="field-label" for="stats-input">Numbers separated by commas or spaces</label><input class="field" id="stats-input" data-input="stats-input" value="'+M.escape(M.statsInput||'')+'" placeholder="e.g. 2, 3, 3, 4"><div id="stats-result">'+(M.statsInput?function(){try{return statsHtml(numbersFrom(M.statsInput));}catch(err){return '<div class="result-box">'+M.escape(err.message)+'</div>';}}():'<div class="result-box">Enter a list to see all four measures.</div>')+'</div></section>';
    else if(tab==='convert')body=M.converter&&typeof M.converter.viewMarkup==='function'?M.converter.viewMarkup():'<section class="card card-pad">Unit converter is not available.</section>';
    else if(tab==='science')body=M.scienceUi&&typeof M.scienceUi.viewMarkup==='function'?M.scienceUi.viewMarkup():'<section class="card card-pad">Scientific tools are not available.</section>';
    else body=solverHtml();
    return '<div class="tools-workspace"><div class="page-heading"><p class="eyebrow">SCIENCE TOOLS</p><h1>'+ (tab==='stats'?'Statistics':tab==='solvers'?'Formula Solvers':tab==='convert'?'Unit Converter':'Scientific Tools')+'</h1></div>'+tabs+'<div class="section-block">'+body+'</div></div>';
  };
'''
s = s[:start] + replacement + s[end:]
s = s.replace("M.toolsTab = 'calc';", "M.toolsTab = 'dashboard';", 1)
s = s.replace("actions['tools-tab']=function(target){M.toolsTab=target.getAttribute('data-tab')||'calc';M.navigate('tools');};", "actions['tools-tab']=function(target){M.toolsTab=target.getAttribute('data-tab')||'dashboard';M.navigate('tools');};\n  actions['open-calculator']=function(){M.toolsTab='calc';M.navigate('tools');};\n  actions['tools-home']=function(){M.toolsTab='dashboard';M.navigate('tools');};", 1)
tools.write_text(s, encoding='utf-8')

extra = r"""
.tools-directory { display:flex; flex-direction:column; gap:18px; }
.tool-directory-group { display:grid; gap:9px; }
.tool-launch-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
.tool-launch-card { display:flex; min-width:0; min-height:78px; align-items:center; gap:11px; padding:12px; border:1px solid rgba(74,144,226,.25); border-radius:14px; color:var(--text-primary,#e7f3ff); background:linear-gradient(145deg,rgba(17,31,52,.94),rgba(8,17,31,.96)); text-align:left; cursor:pointer; transition:transform .18s ease,border-color .18s ease,background .18s ease,box-shadow .18s ease; }
.tool-launch-card:hover,.tool-launch-card:focus-visible { transform:translateY(-2px); border-color:rgba(59,130,246,.7); box-shadow:0 8px 22px rgba(12,70,150,.16); outline:none; }
.tool-launch-icon { display:grid; width:38px; height:38px; flex:0 0 38px; place-items:center; border:1px solid rgba(59,130,246,.34); border-radius:11px; color:#75dfff; background:rgba(37,99,235,.13); font-size:1.25rem; }
.tool-launch-copy { display:grid; min-width:0; gap:4px; }
.tool-launch-copy strong { font-size:.88rem; }
.tool-launch-copy small { color:var(--text-muted,#9aacc2); font-size:.72rem; line-height:1.35; }
.tool-launch-arrow { margin-left:auto; color:#78cfff; font-size:1.35rem; }
@media(max-width:420px) { .tool-launch-grid { grid-template-columns:1fr; } .tool-launch-card { min-height:68px; } }

"""

calculator_fit = r"""
/* Calculator-only screen: use the available app space without squeezing the keypad. */
.calculator-screen {
  display:flex !important; flex-direction:column; width:100%; height:100%;
  min-height:0; max-height:100%; overflow:hidden; padding:0 4px 4px;
}
.calculator-screen > .calculator-device {
  box-sizing:border-box; display:flex; flex:1 1 auto; flex-direction:column;
  width:100%; max-width:none; height:100%; min-height:0; max-height:100%;
  margin:0; padding:clamp(5px,1.5vw,10px); gap:clamp(4px,1vh,8px);
  overflow:hidden;
}
.calculator-screen .calculator-brand { flex:0 0 auto; min-height:30px; margin:0; }
.calculator-screen .calc-lcd {
  flex:0 0 auto; min-height:78px; max-height:clamp(82px,17vh,132px);
  margin:0; overflow:hidden;
}
.calculator-screen .calc-display { min-height:34px; max-height:64px; }
.calculator-screen .calc-keypad {
  display:grid; grid-template-rows:repeat(10,minmax(0,1fr));
  flex:1 1 auto; min-height:0; width:100%; gap:clamp(3px,.65vh,7px);
  overflow:hidden;
}
.calculator-screen .calc-top-row,
.calculator-screen .calc-nav-layout,
.calculator-screen .calc-row {
  display:flex; flex:1 1 0; min-height:0; width:100%;
  gap:clamp(3px,.65vh,7px);
}
.calculator-screen .calc-nav-layout { display:grid; }
.calculator-screen .calc-edge-stack { display:flex; flex-direction:column; min-height:0; gap:3px; }
.calculator-screen .calc-key,
.calculator-screen .calc-keypad button {
  box-sizing:border-box; min-height:0 !important; height:100%;
  padding:2px; font-size:clamp(.72rem,2.8vw,1rem);
}
.calculator-screen .calc-history { flex:0 0 auto; margin:0; }
.calculator-screen .calc-history summary { padding:3px 2px; }
@media(max-width:420px) {
  .calculator-screen { padding:0 2px 2px; }
  .calculator-screen > .calculator-device { padding:4px; gap:3px; }
  .calculator-screen .calc-keypad { gap:3px; }
  .calculator-screen .calc-top-row,
  .calculator-screen .calc-nav-layout,
  .calculator-screen .calc-row { gap:3px; }
  .calculator-screen .calc-key,
  .calculator-screen .calc-keypad button { font-size:clamp(.68rem,3vw,.9rem); }
}
"""
css.write_text(css.read_text(encoding='utf-8')+'\\n'+extra+'\\n'+calculator_fit, encoding='utf-8')

print('Tools dashboard and dedicated calculator viewport applied.')
