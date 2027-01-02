#!/usr/bin/env python3
from pathlib import Path
import sys

public = Path(sys.argv[1]).resolve()
finder = public / "modules" / "research-finder.js"
if not finder.exists():
    raise SystemExit("Research finder module was not found.")

module = r'''(function () {
  'use strict';
  window.Merdd = window.Merdd || {};
  var M = window.Merdd;
  var actions = M.actions || (M.actions = {});
  var submits = M.submitActions || (M.submitActions = {});
  M.views = M.views || {};
  var DOCS = M.ResearchDocs || {};
  M._finderPending = false;
  M._finderResult = null;
  M._finderQuery = M._finderQuery || '';
  M._finderReader = null;
  M._finderReaderDoc = null;

  function text(value) { return String(value === undefined || value === null ? '' : value); }
  function escape(value) { return M.escape(text(value)); }
  function renderFinderIfActive() {
    var root = document.getElementById('view-root');
    if (root && root.getAttribute('data-active-module') === 'ai') M.navigate('ai');
  }
  function termsOf(value) {
    var ignored = Object.create(null);
    'a an and are as at be by for from has have in is it of on or the this to with research'.split(' ').forEach(function (word) { ignored[word] = true; });
    return text(value).toLowerCase().replace(/[^\p{L}\p{N}\s-]/gu, ' ').split(/\s+/).filter(function (word, index, all) { return word.length > 1 && !ignored[word] && all.indexOf(word) === index; }).slice(0, 16);
  }
  function refsOf(item) {
    if (Array.isArray(item.references) && item.references.length) return item.references.filter(function (ref) { return ref && text(ref.title).trim(); });
    if (item.citationTitle || item.citationUrl || item.doi) return [{title:item.citationTitle || 'Source title not provided',doi:item.doi || '',url:item.citationUrl || '',authors:item.citationAuthors || '',year:item.citationYear || '',venue:item.citationVenue || ''}];
    return [];
  }
  function plainDocument(doc) {
    if (!doc || !Array.isArray(doc.sections) || typeof DOCS.plainText !== 'function') return '';
    return doc.sections.map(function (section) { return DOCS.plainText(section.html || ''); }).filter(Boolean).join('\n\n');
  }
  function excerptOf(value, terms) {
    var body = text(value).replace(/\s+/g, ' ').trim();
    if (!body) return '';
    var lower = body.toLowerCase(), at = -1;
    (terms || []).some(function (term) { at = lower.indexOf(term); return at >= 0; });
    if ((terms || []).length && at < 0) return '';
    var wordsBefore = body.slice(0, at >= 0 ? at : 0).match(/\S+/g) || [];
    var words = body.match(/\S+/g) || [];
    var first = Math.max(0, wordsBefore.length - 9), last = Math.min(words.length, first + 20);
    return (first ? '…' : '') + words.slice(first, last).join(' ') + (last < words.length ? '…' : '');
  }
  function highlightTerms(value, terms) {
    var str = text(value), list = (terms || []).filter(Boolean);
    if (!list.length) return escape(str);
    var pattern = list.map(function (term) { return term.replace(/[.*+?^\x24{}()|[\]\\]/g, '\\$&'); }).join('|');
    var regex = new RegExp('(' + pattern + ')', 'ig'), out = '', last = 0, match;
    while ((match = regex.exec(str)) !== null) {
      out += escape(str.slice(last, match.index)) + '<mark class="emry-search-match">' + escape(match[0]) + '</mark>';
      last = match.index + match[0].length;
      if (!match[0].length) regex.lastIndex++;
    }
    return out + escape(str.slice(last));
  }
  async function libraryRecords(query) {
    var terms = termsOf(query);
    if (!terms.length || !M.store || typeof M.store.read !== 'function') return [];
    var items = M.store.read('merdd_articles', []);
    if (!Array.isArray(items)) return [];
    var docs = [];
    try { docs = typeof DOCS.all === 'function' ? await DOCS.all() : []; } catch (err) { docs = []; }
    var docsById = Object.create(null);
    (docs || []).forEach(function (doc) { if (doc && doc.id) docsById[doc.id] = {doc:doc, text:plainDocument(doc)}; });
    return items.map(function (item) {
      if (!item || item.deleted || !item.id) return null;
      var references = refsOf(item), rich = docsById[item.id], content = rich && rich.text ? rich.text : text(item.content || '');
      var abstract = text(item.abstract || '');
      var searchable = [item.title,content,abstract,item.author,references.map(function (ref) { return [ref.title,ref.authors,ref.year,ref.venue,ref.doi,ref.url].join(' '); }).join(' ')].join(' ').toLowerCase();
      var matched = terms.filter(function (term) { return searchable.indexOf(term) >= 0; });
      if (!matched.length) return null;
      var evidence = excerptOf(content, terms), abstractEvidence = excerptOf(abstract, terms);
      var hasFullText = !!(rich && rich.doc) || (!!text(item.content || '').trim() && !item.contentTruncated);
      return {
        id:text(item.id), title:text(item.title || 'Untitled library record'),
        author:text(item.author || 'Author not listed'),
        status:item.status === 'published' || item.publicationState === 'published' ? 'Published in Merdd library' : 'Saved in Merdd',
        contentType:hasFullText ? 'Full research paper' : abstract ? 'Abstract available' : 'Citation/metadata record',
        evidence:evidence, abstractEvidence:abstractEvidence, references:references,
        abstract:abstract, score:matched.length, matchedTerms:matched,
        fullTextAvailable:hasFullText, contentTruncated:!!item.contentTruncated,
        titleText:text(item.title || 'Untitled library record')
      };
    }).filter(Boolean).sort(function (a, b) { return b.score - a.score || a.title.localeCompare(b.title); }).slice(0, 8);
  }
  function renderFinderReader() {
    var record = M._finderReader;
    if (!record) return '';
    var doc = M._finderReaderDoc, sections = doc && Array.isArray(doc.sections) ? doc.sections : [];
    var body = sections.length ? sections.map(function (section, index) {
      return '<section class="emry-full-paper-section"><h3>' + escape(section.title || ('Section ' + (index + 1))) + '</h3><div class="research-rich-reader">' + (typeof DOCS.sanitizeHtml === 'function' ? DOCS.sanitizeHtml(section.html || '') : escape(DOCS.plainText ? DOCS.plainText(section.html || '') : '')) + '</div></section>';
    }).join('') : record.fullText ? '<div class="ai-answer emry-full-paper-legacy">' + escape(record.fullText) + '</div>' : '<p class="result-box">The complete manuscript is not stored on this device.</p>';
    return '<section class="section-block card card-pad emry-full-paper" aria-labelledby="emry-full-paper-title"><div class="section-row"><div><p class="eyebrow">FULL MERDD MANUSCRIPT</p><h2 id="emry-full-paper-title">' + escape(record.title) + '</h2><p class="small-note">' + escape(record.author) + ' · ' + escape(record.status) + '</p></div><button class="btn-secondary btn-small" type="button" data-action="finder-back">Back to results</button></div>' + (record.abstract ? '<div class="emry-full-paper-abstract"><strong>Abstract</strong><p>' + escape(record.abstract) + '</p></div>' : '') + body + '</section>';
  }
  function renderResult(result) {
    if (!result) return '';
    var records = result.records || [], terms = result.terms || [];
    if (!records.length && result.incomplete) return '<section class="section-block card card-pad" role="status"><p class="eyebrow">IN-LIBRARY SEARCH</p><h2>Shared Merdd library could not be confirmed</h2><p class="muted">' + escape(result.error || 'The shared library could not be refreshed.') + ' Emry cannot confirm whether the complete library contains matching evidence.</p><p class="small-note">No external sources were queried. Try again when Merdd sync is available.</p></section>';
    if (!records.length) return '<section class="section-block card card-pad" role="status"><p class="eyebrow">IN-LIBRARY SEARCH</p><h2>Merdd has no matching evidence stored</h2><p class="muted">No matching research paper or material was found in the Merdd library for “' + escape(result.query) + '”. Emry did not search external sources.</p><p class="small-note">Try another keyword or add the material to Merdd.</p></section>';
    var cards = records.map(function (record) {
      var refHtml = record.references.length ? '<ol class="citation-list">' + record.references.map(function (ref) { return '<li class="citation"><strong>' + escape(ref.title) + '</strong>' + (ref.authors || ref.year || ref.venue ? '<p>' + escape([ref.authors,ref.year,ref.venue].filter(Boolean).join(' · ')) + '</p>' : '') + ((ref.doi || ref.url) ? '<p class="small-note">Citation data: ' + escape(ref.doi || ref.url) + '</p>' : '') + '</li>'; }).join('') + '</ol>' : '<p class="small-note">No source reference is attached to this Merdd record.</p>';
      var excerpt = record.evidence || record.abstractEvidence;
      var passage = excerpt ? '<p><strong>Matching passage · 20 words</strong></p><blockquote class="article-snippet emry-search-excerpt">' + highlightTerms(excerpt,terms) + '</blockquote>' : '<p class="small-note">The keyword matched the title or citation metadata; no matching manuscript passage is stored.</p>';
      var read = record.fullTextAvailable ? '<button class="btn-primary btn-small" type="button" data-action="finder-read" data-id="' + escape(record.id) + '">Read full paper</button>' : '<p class="small-note">Full manuscript text is not available on this device, so an incomplete preview will not be presented as the full paper.</p>';
      return '<article class="citation emry-result-card"><span class="badge">' + escape(record.contentType) + '</span><h3>' + highlightTerms(record.title,terms) + '</h3><p class="small-note">Merdd record ID: ' + escape(record.id) + ' · ' + escape(record.author) + ' · ' + escape(record.status) + '</p>' + passage + '<p><strong>Source references</strong></p>' + refHtml + read + '</article>';
    }).join('');
    return (result.incomplete ? '<p class="section-block small-note" role="status">The shared-library refresh was unavailable. These are matching records from the local Merdd snapshot only.</p>' : '') + '<p class="section-block small-note" role="status">Found ' + escape(records.length) + ' matching in-library record(s) for “' + escape(result.query) + '”. No external sources were queried.</p><section class="section-block card card-pad emry-search-results"><p class="eyebrow">MATCHING MERDD MATERIAL</p><div class="citation-list">' + cards + '</div></section>';
  }
  function emryGlyphMarkup() {
    return '<svg class="emry-title-glyph" viewBox="0 0 56 56" aria-hidden="true" focusable="false"><defs><linearGradient id="emry-title-lens-light" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8be9ff"/><stop offset=".55" stop-color="#44caff"/><stop offset="1" stop-color="#6c8dff"/></linearGradient></defs><path class="emry-handle" d="M34.5 34.5 47 47"/><circle class="emry-lens" cx="22" cy="22" r="15.5"/><path class="emry-hand-hour" d="M22 22 28.0 26.2"/><path class="emry-hand-minute" d="M22 22 30.5 15.8"/><circle class="emry-pivot" cx="22" cy="22" r="1.8"/></svg>';
  }
  M.views.ai = function () {
    var content = M._finderReader ? renderFinderReader() : M._finderPending ? '<section class="section-block result-box" role="status" aria-live="polite">Searching saved Merdd research and material…</section>' : renderResult(M._finderResult);
    return '<div class="emry-search-page"><div class="page-heading"><p class="eyebrow">MODEL-FREE · IN-LIBRARY ONLY</p><h1 class="emry-title">' + emryGlyphMarkup() + 'emry</h1><p class="muted">Search research and material already stored in Merdd. Emry uses no model and never queries public sources. Results quote matching passages from exact Merdd records.</p></div><section class="card card-pad"><form data-submit="finder-search" class="emry-search-form" novalidate><label class="field-label" for="finder-query">Keyword or phrase</label><div class="emry-search-row"><input class="field" type="search" id="finder-query" name="query" maxlength="180" required inputmode="search" enterkeyhint="search" autocomplete="off" value="' + escape(M._finderQuery) + '" placeholder="Search the Merdd research library"><button class="btn-primary" type="submit" ' + (M._finderPending ? 'disabled' : '') + '>Search</button></div><p class="small-note">Search is limited to saved or synced Merdd research. Each result shows a short matching excerpt; Read full paper opens the complete stored manuscript.</p><div class="row spread">' + (M._finderResult ? '<button class="btn-secondary btn-small" type="button" data-action="finder-clear">Clear results</button>' : '') + '</div></form></section><div id="emry-search-status" class="sr-only" role="status" aria-live="polite" aria-atomic="true"></div>' + content + '<section class="section-block card card-pad"><p class="eyebrow">SCOPE AND EVIDENCE</p><p class="small-note">Search matches Merdd titles, manuscript text, abstracts, authors and attached citation data. Abstracts are metadata, not full text. No subject filters, outbound links or external lookups are used here.</p></section></div>';
  };

  submits['finder-search'] = async function (form, event) {
    event.preventDefault();
    if (M._finderPending) return;
    var field = form.elements.query, raw = field ? field.value.trim() : '';
    if (field) field.blur();
    if (raw.length < 2 || raw.length > 180 || !termsOf(raw).length) { M.toast('Enter a keyword or phrase (2–180 characters).'); return; }
    M._finderQuery = raw;
    M._finderPending = true; M._finderResult = null; M._finderReader = null; M._finderReaderDoc = null;
    M.navigate('ai');
    var records = await libraryRecords(raw), syncAvailable = !!(M.sync && typeof M.sync.getEndpoint === 'function' && M.sync.getEndpoint());
    if (syncAvailable && typeof M.sync.refresh === 'function') {
      try {
        var refreshed = await Promise.race([M.sync.refresh(), new Promise(function (resolve) { window.setTimeout(function () { resolve(null); }, 3000); })]);
        records = await libraryRecords(raw);
        M._finderResult = {query:raw,terms:termsOf(raw),records:records,incomplete:refreshed !== true,error:refreshed === true ? '' : 'The Merdd shared library could not be refreshed.'};
      } catch (err) {
        M._finderResult = {query:raw,terms:termsOf(raw),records:records,incomplete:true,error:'The shared Merdd library could not be confirmed. Showing matching local records only.'};
      }
    }
    if (!M._finderResult || M._finderResult.query !== raw) M._finderResult = {query:raw,terms:termsOf(raw),records:records};
    M._finderPending = false;
    renderFinderIfActive();
  };
  actions['finder-read'] = async function (target) {
    var id = target.getAttribute('data-id'), items = M.store.read('merdd_articles', []);
    var item = Array.isArray(items) ? items.filter(function (record) { return record && record.id === id && !record.deleted; })[0] : null;
    if (!item) { M.toast('This Merdd research record is no longer available.'); return; }
    var doc = null;
    try { doc = typeof DOCS.get === 'function' ? await DOCS.get(id) : null; } catch (err) { doc = null; }
    if (item.contentTruncated && !doc) { M.toast('The complete manuscript is not stored on this device. The partial preview was not opened as a full paper.'); return; }
    var refs = refsOf(item), fullText = doc ? plainDocument(doc) : text(item.content || '');
    M._finderReader = {id:id,title:text(item.title || 'Untitled research paper'),author:text(item.author || 'Author not listed'),status:item.status === 'published' || item.publicationState === 'published' ? 'Published in Merdd library' : 'Saved in Merdd',abstract:text(item.abstract || ''),references:refs,fullText:fullText};
    M._finderReaderDoc = doc;
    renderFinderIfActive();
  };
  actions['finder-back'] = function () { M._finderReader = null; M._finderReaderDoc = null; renderFinderIfActive(); };
  actions['finder-clear'] = function () { M._finderQuery = ''; M._finderResult = null; M._finderReader = null; M._finderReaderDoc = null; M.navigate('ai'); };
}());
'''
finder.write_text(module, encoding="utf-8")

css_path = public / "research.css"
css = css_path.read_text(encoding="utf-8")
marker = "/* Emry Scholar-style search and full-paper reader. */"
if marker not in css:
    css += r"""

/* Emry Scholar-style search and full-paper reader. */
.emry-search-page{max-width:100%;min-width:0;overflow-x:hidden}
.emry-search-form{display:grid;gap:10px}
.emry-search-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:stretch}
.emry-search-row .field{min-width:0;min-height:48px}
.emry-search-row button{min-height:48px;min-width:96px}
.emry-search-match{padding:0 .12em;border-radius:3px;color:#06131d;background:#67e8f9;font-weight:800}
.emry-search-excerpt{line-height:1.65;overflow-wrap:anywhere}
.emry-result-card{min-width:0;overflow-wrap:anywhere}
.emry-result-card .citation-list{padding-left:1.2rem}
.emry-full-paper{min-width:0;overflow-wrap:anywhere}
.emry-full-paper-section{margin:18px 0}
.emry-full-paper-section h3{margin-bottom:10px}
.emry-full-paper-abstract{padding:12px 14px;margin:14px 0;border-left:3px solid #22d3ee;background:rgba(34,211,238,.07);border-radius:8px}
.emry-full-paper .research-rich-reader{max-width:100%;overflow-wrap:anywhere}
.emry-search-page button:focus-visible,.emry-search-page input:focus-visible{outline:3px solid #67e8f9;outline-offset:2px}
html:has(.emry-search-page),body:has(.emry-search-page),#view-root:has(.emry-search-page){max-width:100%;overflow-x:hidden}
@media(max-width:619px){.emry-search-row{grid-template-columns:minmax(0,1fr)}.emry-search-row button{width:100%}.emry-full-paper .section-row{align-items:flex-start;flex-wrap:wrap}}
"""
    css_path.write_text(css, encoding="utf-8")
print("Emry search, excerpt highlighting, full-paper reader and mobile UX patch applied.")
