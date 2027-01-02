#!/usr/bin/env python3
from pathlib import Path
import re, sys

public = Path(sys.argv[1]).resolve()
path = public / "modules" / "research.js"
source = path.read_text(encoding="utf-8")

# Remove retired subject/status/collection filters and external metadata lookup state.
for pattern in [
    r"^  M\._researchTag = .*?\n", r"^  M\._researchStatus = .*?\n",
    r"^  if \(M\._researchStatus === 'pending'\).*?\n", r"^  M\._researchFolder = .*?\n",
    r"^  M\._researchDiscoveryQuery = .*?\n", r"^  M\._researchDiscovery = .*?\n",
    r"^  M\._researchDiscoveryPending = .*?\n", r"^  M\._researchDiscoveryLastRequestAt = .*?\n",
    r"^  M\._publishedAuthor = .*?\n", r"^  M\._publishedTag = .*?\n",
    r"^  var tags = \[.*?\];\n"
]:
    source = re.sub(pattern, "", source, flags=re.M)

helpers = r"""
  function highlight(value, query) {
    var str = text(value), terms = text(query).trim().split(/\s+/).filter(Boolean);
    if (!terms.length) return escape(str);
    var pattern = terms.map(function (term) { return term.replace(/[.*+?^\x24{}()|[\]\\]/g, '\\$&'); }).join('|');
    if (!pattern) return escape(str);
    var regex = new RegExp('(' + pattern + ')','ig'), out = '', last = 0, match;
    while ((match = regex.exec(str)) !== null) {
      out += escape(str.slice(last,match.index)) + '<mark class="research-search-match">' + escape(match[0]) + '</mark>';
      last = match.index + match[0].length;
      if (!match[0].length) regex.lastIndex++;
    }
    return out + escape(str.slice(last));
  }
  function queryTerms(query) { return text(query).toLowerCase().trim().split(/\s+/).filter(Boolean); }
  function excerptAround(value, query, limit) {
    var body = text(value).replace(/\s+/g,' ').trim();
    if (!body) return '';
    var terms = queryTerms(query), lower = body.toLowerCase(), at = -1;
    for (var i = 0; i < terms.length; i++) { at = lower.indexOf(terms[i]); if (at >= 0) break; }
    if (terms.length && at < 0) return '';
    var words = body.match(/\S+/g) || [];
    if (!words.length) return '';
    var before = body.slice(0,at >= 0 ? at : 0).match(/\S+/g) || [];
    var first = Math.max(0,before.length - 9), last = Math.min(words.length,first + (limit || 20));
    return (first ? '…' : '') + words.slice(first,last).join(' ') + (last < words.length ? '…' : '');
  }
  function documentText(doc) {
    if (!doc || !Array.isArray(doc.sections)) return '';
    return doc.sections.map(function (section) { return DOCS.plainText(section.html || ''); }).filter(Boolean).join('\n\n');
  }
  function itemSearchText(item, body) {
    var refs = referencesOf(item);
    return [item.title,item.subtitle,item.sectionTitles && item.sectionTitles.join(' '),body,item.abstract,item.keywords,item.author,item.folder,Array.isArray(item.tags) ? item.tags.join(' ') : '',refs.map(referenceText).join(' ')].join(' ').toLowerCase();
  }
  function filteredItems() {
    var items = allItems().filter(function (item) { return item && !item.deleted; }), q = text(M._researchQuery).trim();
    if (q && M._researchSearchIndexedQuery === q && Array.isArray(M._researchSearchResults)) {
      var byId = {}; M._researchSearchResults.forEach(function (entry) { byId[entry.id] = entry; });
      items = items.filter(function (item) { return !!byId[item.id]; }).map(function (item) { item._researchSearchBody = byId[item.id].body; return item; });
    } else if (q) {
      var terms = queryTerms(q);
      items = items.filter(function (item) { return terms.every(function (term) { return itemSearchText(item,text(item.content || '')).indexOf(term) >= 0; }); });
    }
    items.sort(function (a,b) {
      if (M._researchSort === 'title') return text(a.title).localeCompare(text(b.title));
      if (M._researchSort === 'author') return text(a.author).localeCompare(text(b.author)) || text(a.title).localeCompare(text(b.title));
      return text(b.updatedAt || b.createdAt).localeCompare(text(a.updatedAt || a.createdAt));
    });
    return items;
  }
  function renderList() {
    var root = document.getElementById('research-list'); if (!root) return;
    root.setAttribute('aria-busy', M._researchSearchPending ? 'true' : 'false');
    var items = filteredItems(), query = text(M._researchQuery).trim();
    if (M._researchSearchPending) { root.innerHTML = '<div class="result-box" role="status" aria-live="polite">Searching your saved research…</div>'; return; }
    if (!items.length) { root.innerHTML = '<div class="empty-state card">' + (query ? 'No saved research matches “' + escape(query) + '”. Try another keyword.' : 'Your Research library is empty. Create a new document to begin.') + '</div>'; return; }
    root.innerHTML = items.map(function (item) {
      var refs = referencesOf(item), state = statusOf(item), body = text(item._researchSearchBody || item.content || item.abstract || '');
      var modified = M.dateLabel(item.updatedAt || item.createdAt), title = item.title || 'Untitled draft';
      var preview = excerptAround(body,query,20) || excerptAround(text(item.abstract || ''),query,20) || excerptAround(body,'',20) || 'No manuscript text is stored in this searchable record.';
      return '<article class="article-card card research-document-card"><div class="article-meta"><span>' + escape(item.author || 'Author not selected') + '</span><span class="research-status research-status-' + escape(state) + '">' + escape(statusLabel(item)) + '</span></div><h3>' + highlight(title,query) + '</h3>' + (item.subtitle ? '<p class="small-note">' + highlight(item.subtitle,query) + '</p>' : '') + '<p class="article-snippet research-search-excerpt">' + highlight(preview,query) + '</p><p class="small-note">' + (refs.length ? 'Sources: ' + escape(refs.length) : 'No source references') + ' · ' + escape(item.wordCount || wordCount(body)) + ' words · Modified ' + escape(modified) + '</p><div class="row research-card-actions"><button class="btn-primary btn-small" type="button" data-action="research-open" data-id="' + escape(item.id) + '">Read full document</button>' + (state === 'draft' ? '<button class="btn-secondary btn-small" type="button" data-action="research-edit" data-id="' + escape(item.id) + '">Edit</button><button class="btn-secondary btn-small" type="button" data-action="research-rename" data-id="' + escape(item.id) + '">Rename</button><button class="btn-secondary btn-small" type="button" data-action="research-duplicate" data-id="' + escape(item.id) + '">Duplicate</button><button class="btn-danger btn-small" type="button" data-action="research-delete" data-id="' + escape(item.id) + '">Delete</button>' : '<button class="btn-secondary btn-small" type="button" data-action="research-duplicate" data-id="' + escape(item.id) + '">Duplicate as draft</button>') + '</div></article>';
    }).join('');
  }
  async function runResearchSearch(query) {
    var raw = text(query).trim(), requestId = (M._researchSearchRequestId || 0) + 1;
    M._researchSearchRequestId = requestId;
    M._researchQuery = raw; M._researchSearchPending = !!raw;
    M._researchSearchResults = null; M._researchSearchIndexedQuery = '';
    renderList();
    if (!raw) { M._researchSearchPending = false; renderList(); return; }
    try {
      var items = allItems().filter(function (item) { return item && !item.deleted; });
      var docs = await DOCS.all().catch(function () { return []; }), docsById = {};
      (docs || []).forEach(function (doc) { docsById[doc.id] = documentText(doc); });
      var terms = queryTerms(raw), matches = [];
      items.forEach(function (item) {
        var body = docsById[item.id] || text(item.content || ''), searchable = itemSearchText(item,body);
        if (terms.every(function (term) { return searchable.indexOf(term) >= 0; })) matches.push({id:item.id,body:body});
      });
      if (requestId !== M._researchSearchRequestId) return;
      M._researchSearchResults = matches; M._researchSearchIndexedQuery = raw;
    } catch (err) {
      if (requestId !== M._researchSearchRequestId) return;
      M._researchSearchResults = null; M._researchSearchIndexedQuery = '';
      M.toast('Search could not read the complete local research index. Showing available saved text.');
    }
    if (requestId !== M._researchSearchRequestId) return;
    M._researchSearchPending = false; renderList();
  }
"""
start = source.index("  function highlight(value, query) {")
end = source.index("  function statusLabel(item)", start)
source = source[:start] + helpers + source[end:]

# Remove the old duplicate list renderer if present.
first = source.find("  function filteredItems() {")
second = source.find("  function filteredItems() {", first + 1)
if second >= 0:
    end = source.index("  function renderReader() {", second)
    source = source[:second] + source[end:]

# Remove external scholarly metadata discovery and its action handlers.
if "  function renderDiscovery() {" in source:
    start = source.index("  function renderDiscovery() {")
    end = source.index("  function renderManager() {", start)
    source = source[:start] + source[end:]
source = source.replace(" + renderDiscovery()", "")
for pattern in [
    r"^  actions\['research-filter'\] = .*?\n",
    r"^  inputs\['research-search'\] = .*?\n",
    r"^  inputs\['published-search'\] = .*?\n",
    r"^  changes\['research-status'\] = .*?\n",
    r"^  changes\['research-folder'\] = .*?\n",
    r"^  changes\['published-author'\] = .*?\n",
    r"^  changes\['published-topic'\] = .*?\n"
]:
    source = re.sub(pattern, "", source, flags=re.M)
for key, next_key in [
    ("  actions['research-use-citation'] =", "  submits['research-form']"),
    ("  submits['research-discovery-form'] =", "  M.beforeLeave.research =")
]:
    if key in source:
        start = source.index(key)
        end = source.index(next_key, start)
        source = source[:start] + source[end:]

manager = r"""
  function renderManager() {
    return '<section class="section-block card card-pad"><div class="section-row"><div><p class="eyebrow">YOUR MERDD LIBRARY</p><h2>Research documents</h2></div><button class="btn-primary" type="button" data-action="research-new">New document</button></div><p class="small-note">New work stays Still in Progress until you explicitly publish it. Published items are also indexed below in Published Notes.</p><form data-submit="research-search-form" class="research-search-form"><label class="field-label" for="research-search">Search your research library</label><div class="research-search-row"><input class="field" id="research-search" name="query" type="search" inputmode="search" enterkeyhint="search" autocomplete="off" maxlength="160" placeholder="Enter a keyword or phrase" value="' + escape(M._researchQuery) + '" aria-describedby="research-search-help"><button class="btn-primary" type="submit">Search</button></div><p class="small-note" id="research-search-help">Results show a short excerpt around the matching words. Select Read full document to open the complete saved manuscript.</p></form><div class="research-manager-controls"><label><span class="field-label">Sort by</span><select class="select" data-change="research-sort"><option value="modified"' + (M._researchSort === 'modified' ? ' selected' : '') + '>Last modified</option><option value="title"' + (M._researchSort === 'title' ? ' selected' : '') + '>Title</option><option value="author"' + (M._researchSort === 'author' ? ' selected' : '') + '>Author</option></select></label></div><div id="research-list" class="article-list" aria-live="polite" aria-busy="' + (M._researchSearchPending ? 'true' : 'false') + '"></div></section>';
  }
"""
source = re.sub(r"  function renderManager\(\) \{.*?(?=\n  function )", manager.rstrip(), source, count=1, flags=re.S)

published = r"""
  function renderPublishedNotes() {
    var items = PUB.listPublished(), query = text(M._publishedQuery).trim().toLowerCase();
    items = items.filter(function (item) {
      var publication = item.publication || {};
      var search = [item.title,item.subtitle,item.abstract,item.content,item.author,publication.author,publication.citationId,item.keywords,item.folder].join(' ').toLowerCase();
      return !query || search.indexOf(query) >= 0;
    });
    items.sort(function (a,b) {
      if (M._publishedSort === 'oldest') return text(a.publication && a.publication.publishedAt).localeCompare(text(b.publication && b.publication.publishedAt));
      if (M._publishedSort === 'title') return text(a.title).localeCompare(text(b.title));
      if (M._publishedSort === 'author') return text(a.publication && a.publication.author || a.author).localeCompare(text(b.publication && b.publication.author || b.author)) || text(a.title).localeCompare(text(b.title));
      return text(b.publication && b.publication.publishedAt).localeCompare(text(a.publication && a.publication.publishedAt));
    });
    var cards = items.map(function (item) {
      var publication = item.publication || {}, author = publication.author || item.author || 'Not recorded in legacy data';
      var date = publication.publishedAt ? M.dateLabel(publication.publishedAt) : 'Not recorded in legacy data';
      var body = text(item.content || ''), preview = excerptAround(body,query,20) || excerptAround(text(item.abstract || ''),query,20) || excerptAround(body,'',20) || 'No text preview is stored for this record.';
      var modified = publication.modified ? '<span class="research-modified-flag">Modified since publication · ' + escape(M.dateLabel(publication.modifiedAt || item.updatedAt)) + '</span>' : '';
      var edit = canEdit(item) ? '<button class="btn-secondary btn-small" type="button" data-action="research-edit" data-id="' + escape(item.id) + '">Edit published note</button>' : '';
      return '<article class="article-card card research-document-card research-published-card"><div class="article-meta"><span>' + escape(author) + '</span><span class="research-status research-status-published">Published</span></div><h3>' + highlight(item.title || 'Untitled record',query) + '</h3><p class="small-note"><strong>' + escape(publicationDateLabel(publication)) + ':</strong> ' + escape(date) + ' · <strong>Citation ID:</strong> <code>' + escape(publication.citationId || 'Not recorded') + '</code></p>' + (modified ? '<p>' + modified + '</p>' : '') + (item.abstract ? '<p class="research-published-abstract"><strong>Abstract:</strong> ' + highlight(item.abstract,query) + '</p>' : '') + '<div class="research-published-preview"><strong>Matching excerpt</strong><p>' + highlight(preview,query) + '</p></div><div class="row research-card-actions"><button class="btn-primary btn-small" type="button" data-action="research-open" data-id="' + escape(item.id) + '">Read full document</button>' + edit + '<button class="btn-secondary btn-small" type="button" data-action="research-duplicate" data-id="' + escape(item.id) + '">Duplicate as Still in Progress</button></div></article>';
    }).join('');
    return '<section class="section-block card card-pad research-published-notes" aria-labelledby="published-notes-title"><div class="page-heading"><p class="eyebrow">LOCAL PUBLICATION INDEX</p><h2 id="published-notes-title">Published Notes</h2><p class="muted">Published records stay in this browser. Merdd citation IDs are stable in the saved local record; author attribution is not authentication and local records are not tamper-protected.</p></div><form data-submit="published-search-form" class="research-search-form research-published-controls"><label><span class="field-label">Search published notes</span><input class="field" type="search" name="query" inputmode="search" enterkeyhint="search" autocomplete="off" maxlength="180" value="' + escape(M._publishedQuery) + '" placeholder="Search title, content, abstract, author or citation ID"></label><button class="btn-primary" type="submit">Search</button><label><span class="field-label">Sort by</span><select class="select" data-change="published-sort"><option value="newest"' + (M._publishedSort === 'newest' ? ' selected' : '') + '>Newest publication</option><option value="oldest"' + (M._publishedSort === 'oldest' ? ' selected' : '') + '>Oldest publication</option><option value="title"' + (M._publishedSort === 'title' ? ' selected' : '') + '>Title</option><option value="author"' + (M._publishedSort === 'author' ? ' selected' : '') + '>Author</option></select></label></form><div class="research-published-list">' + (cards || '<div class="empty-state">' + (PUB.listPublished().length ? 'No Published Notes match that search.' : 'Nothing has been published yet. Save your work as Still in Progress or use Publish in the editor.') + '</div>') + '</div></section>';
  }
"""
source = re.sub(r"  function renderPublishedNotes\(\) \{.*?(?=\n  function refreshPublishedNotes\()", published.rstrip(), source, count=1, flags=re.S)

# Remove Topic from the editor; legacy tag arrays remain stored but are no longer exposed as filters.
source = re.sub(r"^\s*var opts = tags\.map\(.*?\n", "", source, flags=re.M)
topic_pattern = r'<div class="form-grid two-col"><div><label class="field-label" for="research-author">Author</label>\' \+ authorControl \+ \'</div><div><label class="field-label" for="research-tag">Topic</label><select.*?</select></div></div>'
source, count = re.subn(topic_pattern, r'<div><label class="field-label" for="research-author">Author</label>\' + authorControl + \'</div>', source, count=1, flags=re.S)
if count == 0 and 'research-tag' in source:
    raise SystemExit("Research UX patch could not safely remove the Topic editor field")
source = source.replace("article.tags = [f.tag.value || tags[0]];", "article.tags = Array.isArray(article.tags) ? article.tags.slice() : [];")
source = source.replace("tags:[tags[0]],", "tags:[],")

# Enter on either search form submits and blurs the active field, dismissing the mobile keyboard.
search_handlers = r"""
  submits['research-search-form'] = async function (form,event) {
    event.preventDefault();
    var field = form.elements.query, query = field ? field.value.trim() : '';
    if (field) field.blur();
    await runResearchSearch(query);
  };
  submits['published-search-form'] = function (form,event) {
    event.preventDefault();
    var field = form.elements.query;
    M._publishedQuery = field ? field.value.trim() : '';
    if (field) field.blur();
    refreshPublishedNotes();
  };
"""
if "submits['research-search-form']" not in source:
    source = source.replace("  submits['research-form'] = async function (form,event) {", search_handlers + "  submits['research-form'] = async function (form,event) {", 1)

# Invalidate search snapshots when content changes or a synced record is confirmed.
source = source.replace("        storeMetadata(snapshot);\n", "        storeMetadata(snapshot);\n        M._researchSearchResults = null; M._researchSearchIndexedQuery = '';\n", 1)
source = source.replace("item.title = title; item.updatedAt = new Date().toISOString();", "item.title = title; item.updatedAt = new Date().toISOString(); M._researchSearchResults = null; M._researchSearchIndexedQuery = '';")
source = source.replace("if (changed) { var saved = M.store.write('merdd_articles',items);", "if (changed) { M._researchSearchResults = null; M._researchSearchIndexedQuery = ''; var saved = M.store.write('merdd_articles',items);")
source = re.sub(r"M\._researchQuery = '';.*?M\._researchSort = 'modified';",
    "M._researchQuery = ''; M._researchSearchResults = null; M._researchSearchIndexedQuery = ''; M._researchSearchPending = false; M._researchSearchRequestId = (M._researchSearchRequestId || 0) + 1; M._researchSort = 'modified';",
    source, count=1)

# Do not open a truncated legacy preview as though it were the complete paper.
open_line = "    try { M._researchReaderDoc = await DOCS.get(id); } catch (err) { M._researchReaderDoc = null; }\n"
guard = "    if (item.contentTruncated && !M._researchReaderDoc) { M._researchReaderId = ''; M.toast('The full manuscript is not available in this browser. Only a truncated legacy preview was retained; no incomplete paper was opened as full text.'); return; }\n"
if open_line in source and guard not in source:
    source = source.replace(open_line, open_line + guard, 1)

path.write_text(source, encoding="utf-8")

css_path = public / "research.css"
css = css_path.read_text(encoding="utf-8")
marker = "/* Search-first Research library: clear keyboard submission and readable match excerpts. */"
if marker not in css:
    css += r"""

/* Search-first Research library: clear keyboard submission and readable match excerpts. */
.research-page .research-search-form{display:grid;gap:9px;margin:12px 0 16px}
.research-page .research-search-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:9px;align-items:stretch}
.research-page .research-search-row .field{min-width:0;min-height:46px}
.research-page .research-search-row button,.research-page .research-published-controls>button{min-height:46px;min-width:88px}
.research-page .research-search-excerpt{line-height:1.6;overflow-wrap:anywhere}
.research-page mark.research-search-match{padding:0 .12em;border-radius:3px;color:#06131d;background:#67e8f9;font-weight:800}
.research-page .research-manager-controls{grid-template-columns:minmax(180px,260px)}
.research-page .research-published-controls{grid-template-columns:minmax(0,1fr) auto minmax(150px,190px);align-items:end}
.research-page .research-published-controls label{min-width:0}
.research-page button:focus-visible,.research-page input:focus-visible,.research-page textarea:focus-visible,.research-page select:focus-visible,.research-page [contenteditable=true]:focus-visible{outline:3px solid #67e8f9;outline-offset:2px}
.research-page #research-title:focus-visible{outline:3px solid #67e8f9;outline-offset:2px}
.research-page .research-card-actions>button{min-height:42px}
@media(max-width:619px){
 .research-page .research-search-row{grid-template-columns:minmax(0,1fr)}
 .research-page .research-search-row button,.research-page .research-published-controls>button{width:100%}
 .research-page .research-manager-controls{grid-template-columns:minmax(0,1fr)}
 .research-page .research-published-controls{grid-template-columns:minmax(0,1fr)}
 .research-page .research-card-actions{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
}
html:has(.research-page),body:has(.research-page),#view-root:has(.research-page){max-width:100%;overflow-x:hidden}
.research-page .research-editor-tools{contain:paint}
"""
    css_path.write_text(css, encoding="utf-8")

if "renderDiscovery()" in source or "research-discovery-form" in source or "research-tag" in source:
    raise SystemExit("Retired Research discovery or subject controls remain")
if "submits['research-search-form']" not in source or "submits['published-search-form']" not in source:
    raise SystemExit("Research search submit handlers are missing")
if "async function runResearchSearch(query)" not in source or "Read full document" not in source:
    raise SystemExit("Research search or full-reader action is missing")
print("Research search, reader, filters and mobile UX patch applied.")
