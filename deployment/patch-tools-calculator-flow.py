#!/usr/bin/env python3
"""Undo the experimental calculator viewport styling while retaining the Tools directory."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
tools=root/'modules'/'tools.js'
css=root/'calculator.css'
s=tools.read_text(encoding='utf-8')
new="""return groups.map(function(group){return '<div class="calc-row calc-six">'+group.map(button).join('')+'</div>';}).join('');"""
old="return groups.map(function(group){return group.map(button).join('');}).join('');"
if new in s:
    s=s.replace(new,old,1)
# Keep the calculator's own view clean and independent of the Tools directory.
s=s.replace('<div class="tools-workspace calculator-fullscreen"><div class="calculator-toolbar"><button class="btn-secondary btn-small" type="button" data-action="tools-home">‹ Tools</button><span class="eyebrow">SCIENTIFIC CALCULATOR</span></div><section class="calculator-device" aria-label="Scientific calculator">','<div class="tools-workspace"><section class="calculator-device" aria-label="Scientific calculator">',1)
s=s.replace('</details></section></div>';','</details></section></div>';',1)
c=css.read_text(encoding='utf-8')
marker='/* Dedicated calculator viewport.'
if marker in c:
    a=c.index(marker)
    b=c.index('.tools-directory',a)
    c=c[:a]+c[b:]
css.write_text(c,encoding='utf-8')
tools.write_text(s,encoding='utf-8')
print('Experimental calculator viewport sizing removed; Tools directory retained.')
