#!/usr/bin/env python3
from pathlib import Path
import sys

public = Path(sys.argv[1]).resolve()
research_path = public / "modules" / "research.js"
pdf_path = public / "modules" / "research-pdf.js"
research = research_path.read_text(encoding="utf-8")
pdf = pdf_path.read_text(encoding="utf-8")

# Open the reader immediately. Loading the rich document and version history must
# not be prerequisites for displaying the reader shell.
open_marker = "actions['research-open']"
start = research.rfind(open_marker)
if start < 0:
    raise SystemExit("Could not locate the Research open action.")
body_start = research.find("{", start + len(open_marker))
if body_start < 0:
    raise SystemExit("Could not locate the Research open action body.")
end_candidates = [
    research.find("\n  function ", body_start),
    research.find("\n  actions[", body_start),
    research.find("\n  M.afterRender", body_start),
    research.find("\n}());", body_start),
]
end_candidates = [value for value in end_candidates if value >= 0]
end = min(end_candidates) if end_candidates else -1
if end < 0:
    raise SystemExit("Could not locate the end of the Research open action.")

open_action = r'''actions['research-open'] = async function (target) {
    PUB.normalizeLegacyPublished();
    var id = target && target.getAttribute ? target.getAttribute('data-id') : '';
    var item = allItems().filter(function (record) { return record && record.id === id && !record.deleted; })[0];
    if (!item) { M.toast('This research record is no longer available in the Merdd library.'); return; }
    if (M._researchEditor) {
      try { await persistEditorNow(); }
      catch (err) { M.toast('Save your active document before opening another record.'); return; }
    }
    M._researchEditor = null;
    M._researchDoc = null;
    M._researchReaderId = id;
    M._researchReaderDoc = null;
    M._researchVersions = [];
    M._researchVersionsForId = id;

    // Render the reader from the saved record first; do not wait on IndexedDB
    // or publication history before showing the paper.
    rerenderResearch();

    try { M._researchReaderDoc = await DOCS.get(id); }
    catch (err) { M.toast('The rich local document could not be opened; showing its saved text preview.'); }

    if (PUB.isPublished(item)) {
      try {
        await PUB.ensureInitialVersion(item, M._researchReaderDoc || DOCS.fromLegacy(item));
        M._researchVersions = await PUB.versions(id);
      } catch (historyError) {
        M.toast('Earlier versions are not available in this browser. The current record remains available.');
      }
    }
    if (M._researchReaderId === id) rerenderResearch();
  };
  actions['research-download-pdf'] = async function (target) {
    var id = target && target.getAttribute ? target.getAttribute('data-id') : '';
    id = id || M._researchReaderId;
    var item = allItems().filter(function (record) { return record && record.id === id && !record.deleted; })[0];
    if (!item) { M.toast('This research document is no longer available.'); return; }
    if (!M.ResearchPdf || typeof M.ResearchPdf.download !== 'function') {
      M.toast('The PDF export module is unavailable. Reload Merdd and try again.');
      return;
    }
    try {
      var doc = M._researchReaderId === id ? M._researchReaderDoc : null;
      if (!doc) doc = await DOCS.get(id);
      if (!doc) {
        if (item.contentTruncated) throw new Error('The complete manuscript is not stored on this device. PDF export was stopped to avoid an incomplete file.');
        doc = DOCS.fromLegacy(item);
      }
      var result = await M.ResearchPdf.download(item, doc);
      M.toast('PDF exported: ' + result.filename);
    } catch (err) {
      M.toast(err && err.message ? err.message : 'PDF export failed. Your research document was not changed.');
    }
  };
'''
research = research[:start] + open_action + research[end:]

# PDF controls must be available on the reader and on both draft and published
# Research cards. The event handler above is the action target for each button.
a = research.find("  function addPdfActions() {")
b = research.find("  function editorForm()", a)
if a < 0 or b < 0:
    raise SystemExit("Could not locate the Research PDF button insertion function.")
add_pdf = r'''  function addPdfActions() {
    var reader = document.querySelector('.research-reader');
    if (reader && M._researchReaderId && !reader.querySelector('[data-action="research-download-pdf"]')) {
      var close = reader.querySelector('[data-action="research-close-reader"]');
      if (close && close.parentNode) {
        var actionsRow = document.createElement('div');
        actionsRow.className = 'row research-reader-actions';
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn-primary btn-small research-pdf-button';
        button.setAttribute('data-action','research-download-pdf');
        button.setAttribute('data-id',M._researchReaderId);
        button.textContent = 'Export PDF';
        button.setAttribute('aria-label','Export this Research document as a PDF');
        actionsRow.appendChild(button);
        actionsRow.appendChild(close);
        close.parentNode.appendChild(actionsRow);
      }
    }
    Array.prototype.forEach.call(document.querySelectorAll('.research-document-card, .research-published-card'), function (card) {
      if (card.querySelector('[data-action="research-download-pdf"]')) return;
      var open = card.querySelector('[data-action="research-open"]');
      var row = card.querySelector('.research-card-actions');
      if (!open || !row) return;
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn-primary btn-small research-pdf-button';
      button.setAttribute('data-action','research-download-pdf');
      button.setAttribute('data-id',open.getAttribute('data-id') || '');
      button.textContent = 'Export PDF';
      button.setAttribute('aria-label','Export this Research document as a PDF');
      row.insertBefore(button, open.nextSibling);
    });
  }
'''
research = research[:a] + add_pdf + research[b:]
research_path.write_text(research, encoding="utf-8")

# Allow drafts to export with explicit draft metadata. Published exports retain
# their Merdd citation ID and publication date.
old_guard = "if (!record || !M.ResearchPublication || !M.ResearchPublication.isPublished(record)) throw new Error('Only Published research documents can be exported as PDF.');"
if old_guard not in pdf:
    raise SystemExit("Could not locate the PDF publication-only guard.")
pdf = pdf.replace(old_guard, "if (!record) throw new Error('The Research record is unavailable.');\n    var isPublished = !!(M.ResearchPublication && M.ResearchPublication.isPublished(record));", 1)
old_citation_guard = "if (!citationId) throw new Error('This published document does not have a saved Merdd citation ID yet. Refresh Published Notes and try again.');"
if old_citation_guard not in pdf:
    raise SystemExit("Could not locate the citation ID validation.")
pdf = pdf.replace(old_citation_guard, "if (isPublished && !citationId) throw new Error('This published document does not have a saved Merdd citation ID yet. Refresh Published Notes and try again.');", 1)
pdf = pdf.replace("{text:'MERDD RESEARCH ARCHIVE',style:'archiveLabel'},", "{text:isPublished ? 'MERDD RESEARCH ARCHIVE' : 'MERDD RESEARCH DRAFT · NOT PUBLISHED',style:'archiveLabel'},", 1)
pdf = pdf.replace("{text:[{text:'PUBLICATION DATE  ',bold:true,color:'#53647A'},{text:dateLabel(publication.publishedAt)}],style:'metadataLine'},", "{text:[{text:isPublished ? 'PUBLICATION DATE  ' : 'DOCUMENT STATUS  ',bold:true,color:'#53647A'},{text:isPublished ? dateLabel(publication.publishedAt) : 'Draft — not published'}],style:'metadataLine'},", 1)
pdf = pdf.replace("{text:[{text:'MERDD CITATION ID  ',bold:true,color:'#53647A'},{text:citationId,bold:true,color:'#155C55'}],style:'metadataLine'},", "isPublished ? {text:[{text:'MERDD CITATION ID  ',bold:true,color:'#53647A'},{text:citationId,bold:true,color:'#155C55'}],style:'metadataLine'} : null,", 1)
old_citation = "var citation = author + '. (' + publicationYear + '). ' + title + '. Merdd Research Archive. [' + citationId + ']';"
if old_citation not in pdf:
    raise SystemExit("Could not locate the suggested citation builder.")
pdf = pdf.replace(old_citation, "var citation = isPublished ? author + '. (' + publicationYear + '). ' + title + '. Merdd Research Archive. [' + citationId + ']' : author + '. ' + title + '. Draft document exported from Merdd; not a published record.';", 1)
pdf = pdf.replace("subject:'Merdd Research Archive publication ' + citationId", "subject:isPublished ? 'Merdd Research Archive publication ' + citationId : 'Merdd Research draft — not published'", 1)
pdf = pdf.replace("return {margin:[56,0,56,0],columns:[{text:'MERDD RESEARCH ARCHIVE  ·  ' + citationId,fontSize:7.5,color:'#6C7888'}", "return {margin:[56,0,56,0],columns:[{text:isPublished ? 'MERDD RESEARCH ARCHIVE  ·  ' + citationId : 'MERDD RESEARCH DRAFT  ·  NOT PUBLISHED',fontSize:7.5,color:'#6C7888'}", 1)
pdf = pdf.replace("return {filename:filename,size:blob.size,citationId:record.publication.citationId};", "return {filename:filename,size:blob.size,citationId:record.publication && record.publication.citationId || ''};", 1)
pdf_path.write_text(pdf, encoding="utf-8")

print("Research reader now renders before IndexedDB/history work; PDF export controls and handlers support drafts and published documents.")
