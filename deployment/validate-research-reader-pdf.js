'use strict';
const fs=require('fs'),path=require('path');
const root=path.resolve(process.argv[2]||'dist');
const research=fs.readFileSync(path.join(root,'modules/research.js'),'utf8');
const pdf=fs.readFileSync(path.join(root,'modules/research-pdf.js'),'utf8');
function check(name,ok,detail=''){console.log((ok?'PASS ':'FAIL ')+name+(detail?' — '+detail:''));if(!ok)process.exitCode=1;}
const openAt=research.lastIndexOf("actions['research-open'] = async function (target) {");
const openEnd=research.indexOf("  function docMarkup(doc) {",openAt);
const open=openAt>=0&&openEnd>openAt?research.slice(openAt,openEnd):'';
check('Research reader opens immediately before IndexedDB loading',open.includes('rerenderResearch();')&&open.indexOf('rerenderResearch();')<open.indexOf('await DOCS.get(id)'));
check('Research reader rerenders after rich document and version loading',open.lastIndexOf('rerenderResearch();')>open.indexOf('await DOCS.get(id)'));
check('PDF export action is registered',research.includes("actions['research-download-pdf'] = async function"));
check('PDF export button is inserted on draft and published cards',research.includes('.research-document-card, .research-published-card'));
check('PDF export button is added to the full reader',research.includes("reader.querySelector('[data-action=\"research-download-pdf\"]')"));
check('PDF builder supports draft exports',pdf.includes('MERDD RESEARCH DRAFT · NOT PUBLISHED')&&!pdf.includes('Only Published research documents can be exported as PDF.'));
check('Draft exports do not fabricate a Merdd citation ID',pdf.includes('record.publication && record.publication.citationId ||'));
check('Published export still requires a saved citation ID',pdf.includes('if (isPublished && !citationId)'));
console.log('Research reader/PDF acceptance checks complete.');
