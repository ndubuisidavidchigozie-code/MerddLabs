'use strict';
const fs = require('fs');
const vm = require('vm');
const path = require('path');
const publicRoot = path.resolve(process.argv[2] || 'dist');
const source = fs.readFileSync(path.join(publicRoot,'modules/research.js'),'utf8');
const longBody = 'Introductory context about the experiment and the measurement system. The next passage examines quantum coherence in a carefully controlled environment, with observations repeated across multiple samples. The final section discusses limitations and future work.';
const item = {id:'search-rich',title:'A study of coherent systems',author:'David',ownerProfile:'David',content:'Legacy short preview.',contentTruncated:true,wordCount:39,status:'draft',publicationState:'in_progress',shareStatus:'local',createdAt:'2026-01-01T00:00:00.000Z',updatedAt:'2026-01-02T00:00:00.000Z',tags:[],references:[]};
const doc = {id:'search-rich',version:1,sections:[{id:'s1',title:'Results',html:'<p>'+longBody+'</p>'}]};
const storeData = {'merdd_articles':[item]};
const researchList = {innerHTML:'',attributes:{},setAttribute(k,v){this.attributes[k]=v;}};
let rendered = '';
const document = {
  getElementById(id){return id==='research-list'?researchList:null;},
  querySelector(){return null;},querySelectorAll(){return [];},addEventListener(){},
  execCommand(){return true;},activeElement:null
};
const window = {setTimeout(){return 1;},clearTimeout(){},addEventListener(){}};
const M = {
  actions:{},inputActions:{},changeActions:{},submitActions:{},views:{},afterRender:{},beforeLeave:{},
  escape(v){return String(v==null?'':v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');},
  dateLabel(v){return String(v||'');},
  store:{read(k,f){return Object.prototype.hasOwnProperty.call(storeData,k)?storeData[k]:f;},write(k,v){storeData[k]=v;return true;},remove(k){delete storeData[k];}},
  Profiles:{current(){return 'David';},onChange(){}},
  ResearchDocs:{all:async()=>[doc],get:async id=>id==='search-rich'?doc:null,plainText(h){return String(h).replace(/<[^>]*>/g,' ').replace(/\s+/g,' ').trim();},sanitizeHtml(h){return String(h);},fromLegacy(){return doc;},put:async()=>true,remove:async()=>true},
  ResearchPublication:{IN_PROGRESS:'in_progress',PUBLISHED:'published',isPublished(x){return !!x&&(x.status==='published'||x.publicationState==='published');},isLocallyEditable(){return true;},listPublished(){return [];},normalizeLegacyPublished(){},ensureInitialVersion:async()=>true,versions:async()=>[],publish:async()=>item,markModified(){}},
  sync:{onRecord(){}},streaks:{record(){}},certificates:{researcherEarned(){return false;}},
  toast(){},navigate(view){rendered=M.views[view]();}
};
window.Merdd=M;
vm.runInNewContext(source,{window,document,console,Date,Math,Promise,URL,URLSearchParams,FileReader:function(){},setTimeout,clearTimeout,AbortController,Merdd:M},{filename:'research.js'});
function check(name,ok,detail=''){console.log((ok?'PASS ':'FAIL ')+name+(detail?' — '+detail:''));if(!ok)process.exitCode=1;}
(async()=>{
  const markup=M.views.research();
  check('external scholarly metadata search removed',!markup.includes('Search scholarly metadata')&&!markup.includes('Crossref'));
  check('subject/status filters removed',!markup.includes('research-tag')&&!markup.includes('research-filter')&&!markup.includes('published-topic')&&!markup.includes('published-author'));
  check('Enter-ready search form present',markup.includes('enterkeyhint="search"')&&markup.includes('data-submit="research-search-form"'));
  let blurred=false;
  await M.submitActions['research-search-form']({elements:{query:{value:'quantum',blur(){blurred=true;}}}},{preventDefault(){}});
  check('search submission dismisses keyboard',blurred);
  check('full IndexedDB content is searched and keyword highlighted',researchList.innerHTML.includes('<mark class="research-search-match">quantum</mark>')&&researchList.innerHTML.includes('Read full document'));
  const snippet=(researchList.innerHTML.match(/research-search-excerpt[^>]*>(.*?)<\/p>/)||[])[1]||'';
  const words=snippet.replace(/<[^>]+>/g,'').replace(/…/g,'').trim().split(/\s+/).filter(Boolean);
  check('search excerpt capped at twenty words',words.length<=20,String(words.length));
  check('search busy state resets',researchList.attributes['aria-busy']==='false');
  await M.actions['research-open']({getAttribute(n){return n==='data-id'?'search-rich':null;}});
  check('Read full document opens complete rich manuscript',rendered.includes('research-rich-reader')&&rendered.includes('quantum coherence'));
  const actionNames=[...source.matchAll(/data-action=["']([^"']+)/g)].map(x=>x[1]).filter(x=>x.startsWith('research-'));
  const changeNames=[...source.matchAll(/data-change=["']([^"']+)/g)].map(x=>x[1]);
  const submitNames=[...source.matchAll(/data-submit=["']([^"']+)/g)].map(x=>x[1]);
  check('all Research actions have handlers',actionNames.every(x=>typeof M.actions[x]==='function'));
  check('all Research change controls have handlers',changeNames.every(x=>typeof M.changeActions[x]==='function'));
  check('all Research forms have handlers',submitNames.every(x=>typeof M.submitActions[x]==='function'));
  console.log('Research search/reader acceptance complete.');
})();
