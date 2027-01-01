import base64, gzip
_PAYLOAD = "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"
exec(compile(gzip.decompress(base64.b64decode(_PAYLOAD)), __file__, "exec"), globals())


# Simplify the research composer to a focused, Google Keep-style writing surface.
from pathlib import Path as _Path
import re as _re, sys as _sys
_public = _Path(_sys.argv[1]).resolve()
_editor_path = _public / "modules" / "research.js"
_editor = _editor_path.read_text(encoding="utf-8")

def _replace_function(source, name, replacement):
    pattern = r"  function " + _re.escape(name) + r"\([^)]*\) \{.*?(?=\n  function |\n  M\.|\n  window\.|\n\})"
    updated, count = _re.subn(pattern, replacement.rstrip(), source, count=1, flags=_re.S)
    if count != 1:
        raise SystemExit("Simple research editor: could not safely replace " + name)
    return updated

_editor = _replace_function(_editor, "formatToolbar", r"""
  function formatToolbar() {
    var buttons = [['bold','Bold','B'],['italic','Italic','I'],['underline','Underline','U'],['insertUnorderedList','Bulleted list','•']];
    return '<div class="research-editor-tools research-simple-tools" role="toolbar" aria-label="Basic writing tools">' + buttons.map(function (entry) { return '<button type="button" class="research-tool" data-action="research-format" data-cmd="' + escape(entry[0]) + '" aria-label="' + escape(entry[1]) + '" title="' + escape(entry[1]) + '">' + escape(entry[2]) + '</button>'; }).join('') + '<span class="research-tools-spacer"></span><span class="research-editor-hint">Formatting</span></div>';
  }""")
_editor = _replace_function(_editor, "sectionMarkup", r"""
  function sectionMarkup(section) {
    return '<section class="research-section-editor research-simple-section" data-section-id="' + escape(section.id) + '"><input type="hidden" class="research-section-title" value="Note"><div class="research-rich-editor research-simple-body" contenteditable="true" spellcheck="true" role="textbox" aria-multiline="true" aria-label="Research note" data-research-section="' + escape(section.id) + '" data-placeholder="Start writing…">' + DOCS.sanitizeHtml(section.html || '') + '</div></section>';
  }""")
_editor = _replace_function(_editor, "renderEditorComplete", r"""
  function renderEditorComplete() {
    var item = M._researchEditor;
    if (!item) return '';
    var doc = M._researchDoc || DOCS.fromLegacy(item);
    var oldSections = Array.isArray(doc.sections) ? doc.sections : [];
    if (oldSections.length > 1) {
      doc.sections = [{id:oldSections[0].id || ('s-' + Date.now()),title:'Note',html:oldSections.map(function (section) {
        var heading = text(section.title).trim();
        return (heading && heading.toLowerCase() !== 'note' ? '<h2>' + escape(heading) + '</h2>' : '') + DOCS.sanitizeHtml(section.html || '');
      }).join('')}];
    } else if (!oldSections.length) {
      doc.sections = [{id:'s-' + Date.now(),title:'Note',html:''}];
    } else {
      doc.sections = [{id:oldSections[0].id,title:'Note',html:DOCS.sanitizeHtml(oldSections[0].html || '')}];
    }
    M._researchDoc = doc;
    var markup = renderEditor();
    if (!markup) return '';
    return markup + formatToolbar() + editorEndMarkup(item);
  }""")

# Make the source form an optional, collapsed disclosure instead of a large form.
_editor = _editor.replace(
    "return '<div class=\"research-reference-fieldset\">",
    "return '<details class=\"research-advanced-sources\"><summary>Sources and citation details</summary><div class=\"research-reference-fieldset\">",
    1
)
_editor = _editor.replace(
    "</div><input type=\"file\" accept=\"image/png,image/jpeg,image/gif,image/webp\" data-change=\"research-image-file\"",
    "</div></details><input type=\"file\" accept=\"image/png,image/jpeg,image/gif,image/webp\" data-change=\"research-image-file\"",
    1
)
if 'class="research-advanced-sources"' not in _editor:
    raise SystemExit("Simple research editor: optional source disclosure was not installed")
_editor_path.write_text(_editor, encoding="utf-8")

_css_path = _public / "research.css"
_css = _css_path.read_text(encoding="utf-8")
_css += r"""

/* Merdd Research: focused note composer, inspired by the simplicity of a notes app. */
.research-page .research-editor{padding:clamp(14px,3.5vw,26px);border-color:rgba(125,145,180,.18);background:linear-gradient(160deg,rgba(17,24,39,.98),rgba(10,14,23,.98))}
.research-page .research-editor>.row.spread{align-items:center;margin-bottom:12px}
.research-page .research-editor>.row.spread>div .eyebrow{display:none}
.research-page .research-editor>.row.spread h2{margin:0;font-size:1.08rem;font-weight:650;letter-spacing:-.02em}
.research-page .research-editor>.row.spread .research-save-state{max-width:65%;font-size:.72rem;color:#9aa9c2}
.research-page .research-editor>p.muted{display:none}
.research-page .research-writing-form{display:flex;flex-direction:column;gap:0}
.research-page .research-document-meta{display:contents}
.research-page .research-document-meta>div:first-child{display:block;margin:0 0 12px}
.research-page .research-document-meta>div:first-child .field-label{display:none}
.research-page #research-title{min-height:56px;padding:8px 2px;border:0;border-radius:0;border-bottom:1px solid rgba(148,163,184,.14);background:transparent;color:#f1f5f9;font-size:clamp(1.45rem,5vw,1.9rem);font-weight:650;letter-spacing:-.035em;box-shadow:none}
.research-page #research-title::placeholder{color:#78869b;font-weight:500}
.research-page #research-title:focus{outline:0;border-bottom-color:rgba(34,211,238,.55);box-shadow:none}
.research-page .research-document-meta>div:not(:first-child){display:none!important}
.research-page .research-manuscript-heading,.research-page .research-section-heading{display:none!important}
.research-page .research-sections{margin:0}
.research-page .research-section-editor{margin:0;padding:0;border:0;border-radius:0;background:transparent}
.research-page .research-rich-editor.research-simple-body{min-height:clamp(320px,55vh,760px);padding:12px 2px 24px;border:0;border-radius:0;background:transparent;color:#e5eaf2;font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;font-size:1rem;line-height:1.8;letter-spacing:.005em;outline:0;box-shadow:none;caret-color:#22D3EE;overflow-wrap:anywhere}
.research-page .research-rich-editor.research-simple-body:focus{border:0;box-shadow:none}
.research-page .research-rich-editor.research-simple-body:empty:before{content:"Start writing…";color:#748197}
.research-page .research-simple-tools{position:sticky;bottom:calc(76px + env(safe-area-inset-bottom));z-index:8;display:flex;align-items:center;gap:8px;margin:8px -4px 14px;padding:9px 4px;border:0;border-top:1px solid rgba(148,163,184,.13);border-bottom:1px solid rgba(148,163,184,.13);background:rgba(10,14,23,.94);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);overflow:visible}
.research-page .research-simple-tools .research-tool{width:38px;height:38px;min-width:38px;padding:0;border:1px solid rgba(148,163,184,.13);border-radius:11px;background:rgba(21,30,49,.78);color:#cbd5e1;font-size:1rem;font-weight:700}
.research-page .research-simple-tools .research-tool:hover{border-color:rgba(34,211,238,.38);color:#e0f2fe;background:rgba(34,211,238,.08)}
.research-page .research-tools-spacer{flex:1}
.research-page .research-editor-hint{color:#8190a6;font-size:.72rem}
.research-page .research-advanced-sources{margin:8px 0 14px;border:1px solid rgba(148,163,184,.16);border-radius:12px;background:rgba(15,23,42,.48)}
.research-page .research-advanced-sources>summary{padding:12px 14px;color:#a9b8ce;font-size:.82rem;font-weight:600;cursor:pointer;list-style-position:inside}
.research-page .research-advanced-sources[open]>summary{border-bottom:1px solid rgba(148,163,184,.13);color:#dbeafe}
.research-page .research-advanced-sources .research-reference-fieldset{margin:0;padding:14px;border:0}
.research-page .research-image-input{display:none}
.research-page .research-writing-form>.small-note{display:none}
.research-page .research-writing-form>.research-publication-edit-note{display:block;margin:8px 0;padding:10px 12px;font-size:.78rem}
.research-page .research-submit-row{position:sticky;bottom:calc(0px + env(safe-area-inset-bottom));z-index:9;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px;margin:8px -4px -4px;padding:12px 4px 4px;background:linear-gradient(180deg,rgba(10,14,23,0),rgba(10,14,23,.97) 24%)}
.research-page .research-submit-row>button{min-width:0;min-height:46px;padding:10px 8px;font-size:.82rem}
.research-page .research-submit-row>[data-action="research-cancel-editor"]{grid-column:1/-1;min-height:38px}
@media(max-width:480px){.research-page .research-editor{padding:13px}.research-page .research-rich-editor.research-simple-body{min-height:52vh;padding-top:10px;font-size:1rem}.research-page .research-submit-row{grid-template-columns:1fr 1fr}.research-page .research-submit-row>button{font-size:.76rem}}
"""
_css_path.write_text(_css, encoding="utf-8")
print("Applied simplified, single-surface Merdd research editor.")


# Full-screen note canvas: mirror the reference's quiet, edge-to-edge layout.
_css += r"""
/* Full-screen Research writing canvas */
.research-page:has(.research-editor){padding:0!important;margin:0!important}
.research-page .research-editor{position:fixed!important;inset:0!important;z-index:1200!important;width:100vw!important;height:100vh!important;height:100dvh!important;max-height:none!important;min-height:0!important;margin:0!important;padding:calc(env(safe-area-inset-top) + 72px) 22px calc(env(safe-area-inset-bottom) + 86px)!important;border:0!important;border-radius:0!important;box-shadow:none!important;overflow-y:auto!important;overflow-x:hidden!important;background:#0b0b0c!important}
.research-page .research-editor>.row.spread{position:fixed!important;top:calc(env(safe-area-inset-top) + 12px)!important;left:18px!important;right:18px!important;z-index:1202!important;height:42px!important;margin:0!important;pointer-events:none}
.research-page .research-editor>.row.spread>div{display:none!important}
.research-page .research-editor>.row.spread .research-save-state{display:block!important;margin-left:0!important;max-width:45vw!important;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.7rem!important;color:#85909e!important}
.research-page .research-editor>p.muted{display:none!important}
.research-page .research-writing-form{display:block!important;min-height:100%!important}
.research-page .research-document-meta{display:block!important;margin:0!important}
.research-page .research-document-meta>div:first-child{display:block!important;margin:0 0 12px!important}
.research-page .research-document-meta>div:first-child .field-label{display:none!important}
.research-page .research-document-meta>div:not(:first-child){display:none!important}
.research-page #research-title{display:block!important;width:100%!important;min-height:58px!important;padding:7px 0 12px!important;border:0!important;background:transparent!important;color:#f0f0f0!important;font-size:clamp(1.65rem,6vw,2rem)!important;font-weight:500!important;letter-spacing:-.035em!important;box-shadow:none!important}
.research-page #research-title::placeholder{color:#858585!important;font-weight:400!important}
.research-page .research-sections{margin:0!important;padding:0!important}
.research-page .research-section-editor{margin:0!important;padding:0!important;border:0!important;background:transparent!important}
.research-page .research-section-heading,.research-page .research-manuscript-heading{display:none!important}
.research-page .research-rich-editor.research-simple-body{display:block!important;min-height:calc(100dvh - 230px)!important;padding:5px 0 30px!important;border:0!important;border-radius:0!important;background:transparent!important;color:#e7e7e7!important;font-family:Roboto,ui-sans-serif,system-ui,sans-serif!important;font-size:1.04rem!important;font-weight:400!important;line-height:1.72!important;letter-spacing:0!important;outline:0!important;box-shadow:none!important;caret-color:#e7e7e7!important}
.research-page .research-rich-editor.research-simple-body:focus{border:0!important;box-shadow:none!important}
.research-page .research-rich-editor.research-simple-body:empty:before{content:"Note";color:#858585}
.research-page .research-simple-tools{position:fixed!important;left:0!important;right:0!important;bottom:calc(env(safe-area-inset-bottom) + 8px)!important;z-index:1203!important;display:flex!important;align-items:center!important;justify-content:flex-start!important;gap:10px!important;height:58px!important;margin:0!important;padding:8px 18px!important;border:0!important;background:linear-gradient(180deg,rgba(11,11,12,0),#0b0b0c 22%)!important;overflow-x:auto!important;overscroll-behavior-x:contain!important}
.research-page .research-simple-tools .research-tool{flex:0 0 44px!important;width:44px!important;height:44px!important;min-width:44px!important;border:0!important;border-radius:50%!important;background:#202124!important;color:#e8eaed!important;font-size:1.08rem!important}
.research-page .research-simple-tools .research-tool:nth-child(1){font-size:1.35rem!important}
.research-page .research-tools-spacer,.research-page .research-editor-hint{display:none!important}
.research-page .research-submit-row{position:fixed!important;top:calc(env(safe-area-inset-top) + 8px)!important;right:12px!important;bottom:auto!important;left:auto!important;z-index:1204!important;display:flex!important;gap:6px!important;width:auto!important;margin:0!important;padding:0!important;background:transparent!important}
.research-page .research-submit-row>button{min-width:0!important;min-height:38px!important;height:38px!important;padding:0 10px!important;border:0!important;border-radius:18px!important;font-size:.7rem!important;white-space:nowrap!important;box-shadow:none!important}
.research-page .research-submit-row>[data-action="research-cancel-editor"]{grid-column:auto!important;min-height:38px!important}
.research-page .research-advanced-sources{display:none!important}
.research-page .research-writing-form>.small-note,.research-page .research-writing-form>.research-publication-edit-note{display:none!important}
.research-page .research-toolbar-note{display:none!important}
@media(max-width:480px){
 .research-page .research-editor{padding-left:20px!important;padding-right:20px!important}
 .research-page .research-submit-row{gap:3px!important;right:8px!important}
 .research-page .research-submit-row>button{padding:0 7px!important;font-size:.64rem!important}
 .research-page .research-editor>.row.spread{left:12px!important;right:12px!important}
}
"""


# Keep editor keystrokes out of the application-wide delegated input dispatcher.
# Direct, form-scoped autosave avoids module-boundary work on every key event.
_editor_path = _public / "modules" / "research.js"
_editor = _editor_path.read_text(encoding="utf-8")
_editor = _editor.replace(
    'data-submit="research-form" data-input="research-editor-field"',
    'data-submit="research-form"',
    1
)
if 'data-input="research-editor-field"' in _editor:
    raise SystemExit("Keyboard stability: delegated research input hook remains")
_old_after = "M.afterRender.research = function () { renderList(); addPdfActions(); };"
_new_after = """M.afterRender.research = function () {
    renderList();
    addPdfActions();
    var form = editorForm();
    if (form && !form.__merddDirectAutosaveBound) {
      form.__merddDirectAutosaveBound = true;
      form.addEventListener('input', function () {
        if (!M._researchEditor || !M._researchDoc || !form.isConnected) return;
        captureEditor(form);
        scheduleAutosave();
      }, {passive:true});
    }
  };"""
if _old_after not in _editor:
    raise SystemExit("Keyboard stability: research afterRender hook not found")
_editor = _editor.replace(_old_after, _new_after, 1)
_editor_path.write_text(_editor, encoding="utf-8")
print("Applied direct research-editor autosave listener to preserve Android keyboard focus.")


# Remove public scholarly discovery entirely. Merdd Research search is local-library-only.
from pathlib import Path as _Path
import re as _re
_finder_path = _public / "modules" / "research.js"
_finder_source = _finder_path.read_text(encoding="utf-8")

def _replace_js_function(source, pattern, replacement, label):
    updated, count = _re.subn(pattern, replacement, source, count=1, flags=_re.S)
    if count != 1:
        raise SystemExit("Merdd local-only research search: could not safely patch " + label)
    return updated

_finder_source = _replace_js_function(
    _finder_source,
    r"  function renderDiscovery\(\) \{.*?(?=\n  function renderManager\()",
    "  function renderDiscovery() { return ''; }",
    "external discovery interface"
)
_finder_source = _replace_js_function(
    _finder_source,
    r"  actions\['research-use-citation'\] = async function \(target\) \{.*?(?=\n  submits\['research-form'\])",
    "  actions['research-use-citation'] = function () { M.toast('External scholarly results are disabled. Use papers published in the Merdd library.'); };",
    "external citation import action"
)
_finder_source = _replace_js_function(
    _finder_source,
    r"  submits\['research-discovery-form'\] = async function \(form,event\) \{.*?(?=\n  M\.beforeLeave\.research)",
    "  submits['research-discovery-form'] = function (form,event) { if (event) event.preventDefault(); M.toast('External scholarly search is disabled. Search the Merdd library only.'); };",
    "external network search handler"
)
_finder_source = _finder_source.replace(
    "No saved Merdd research matches. Start a local document below, or search scholarly metadata above. External results contain metadata only.",
    "No saved Merdd research matches. Start a document or search the Merdd library."
)
if "api.crossref.org" in _finder_source or "External scholarly metadata" in _finder_source or "Searching a public scholarly metadata index" in _finder_source:
    raise SystemExit("Merdd local-only research search: external scholarly search code remains")
_finder_path.write_text(_finder_source, encoding="utf-8")
print("Disabled all external scholarly search and citation-import paths; Merdd Research now searches only records stored in Merdd.")
