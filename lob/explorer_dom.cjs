// Test real explorer JavaScript against a minimal DOM, not a visual browser.
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
class Element {
  constructor(){this.value='0';this.children=[];this.handlers={};}
  append(...items){this.children.push(...items);}
  replaceChildren(...items){this.children=items;}
  setAttribute(){}
  click(){this.handlers.click?.();}
  remove(){}
  addEventListener(name,fn){this.handlers[name]=fn;}
}
const elements=new Map();let downloaded,tick;const documentEvents={};
const location={pathname:"/explorer.html",search:"",hash:""},events={};
const context={location,URLSearchParams,history:{replaceState(a,b,url){location.hash=url.includes("#")?"#"+url.split("#")[1]:"";}},window:{addEventListener(name,fn){events[name]=fn;}},Blob:class{constructor(parts){this.parts=parts;}},URL:{createObjectURL(blob){downloaded=blob;return "blob:test";},revokeObjectURL(){}},setTimeout:()=>{},setInterval(fn){tick=fn;return 1;},clearInterval(){tick=null;},document:{addEventListener(name,fn){documentEvents[name]=fn;},body:new Element(),getElementById(name){assert(ids.has(name), `Missing HTML control ${name}`);if(!elements.has(name))elements.set(name,new Element());return elements.get(name);},createElement:()=>new Element(),createElementNS:()=>new Element()}};
vm.createContext(context);
const html=fs.readFileSync('results/explorer-demo.html','utf8');
const ids=new Set([...html.matchAll(/id="([^"]+)"/g)].map(match=>match[1]));
vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],context);
const get=name=>context.document.getElementById(name);
assert.equal(get('depth').children.length,10);
assert.equal(get('depth-chart').children.length,50);
assert(get('quotes').textContent.includes('Spread 200'));
assert(get('quotes').textContent.includes('Midpoint 1000000'));
assert.equal(get('previous').disabled,true);
get('export-snapshot').handlers.click();let exported=JSON.parse(downloaded.parts.join(''));
assert.equal(exported.frame.time_ps,'34200000000000000');assert.equal(exported.frame.depth.length,40);
get('export-window').handlers.click();assert.equal(JSON.parse(downloaded.parts.join('')).frames.length,5);
get('next').handlers.click();assert(get('time').textContent.includes('34200000000000001'));
get('next').handlers.click();assert(get('time').textContent.includes('Source row 2'));
get('position').value='4';get('position').handlers.input();assert.equal(get('next').disabled,true);
get('previous').handlers.click();assert(get('time').textContent.includes('Source row 3'));
console.log('Explorer DOM checks passed: depth levels, navigation, ties and precise timestamps.');

get('seek-time').value='34200000000000001';get('seek-mode').value='at';get('seek').handlers.click();
assert.equal(Number(get('position').value),2);
get('next').handlers.click();assert.equal(get('seek-status').textContent,'');
assert(get('time').textContent.includes('Source row 3'));
get('seek-mode').value='before';get('seek').handlers.click();assert.equal(Number(get('position').value),0);
get('seek-time').value='0';get('seek').handlers.click();assert(get('seek-status').textContent.includes('No matching'));
get('seek-time').value='1.2';get('seek').handlers.click();assert(get('seek-status').textContent.includes('integer'));
console.log('Exact BigInt seek, strict cutoff and invalid-input checks passed.');

vm.runInContext('data.frames[0].depth[0]=999800;data.frames[0].depth[1]=10;id("position").value=0;update();',context);
assert(get('quotes').textContent.includes('Crossed quotes'));
vm.runInContext('data.frames[0].depth[1]=0;update();',context);
assert(get('quotes').textContent.includes('unavailable'));
console.log('Best-quote, crossed-book and empty-side checks passed.');

get('position').value='0';get('speed').value='100';get('play').handlers.click();
assert.equal(get('play').textContent,'Pause');tick();assert.equal(Number(get('position').value),1);
while(tick)tick();assert.equal(Number(get('position').value),4);assert.equal(get('play').textContent,'Play');
get('play').handlers.click();context.document.hidden=true;documentEvents.visibilitychange();assert.equal(tick,null);
console.log('Playback stops at window end and when the page is hidden.');

location.hash='#row=2';events.hashchange();assert.equal(Number(get('position').value),2);
assert(get('time').textContent.includes('34200000000000001'));
location.hash='#row=999999999999999999999';events.hashchange();assert.equal(Number(get('position').value),0);
console.log('Bookmarked source rows restore without rounding or escaping the exported window.');


assert.equal(vm.runInContext('clockTime("0")',context),'00:00:00.000000000000');
assert.equal(vm.runInContext('clockTime("34200000000000001")',context),'09:30:00.000000000001');
assert.equal(vm.runInContext('clockTime("86399999999999999")',context),'23:59:59.999999999999');
assert(get('time').textContent.includes('09:30:00.000000000000'));
console.log('Clock labels preserve all twelve fractional digits using integer arithmetic.');


assert.equal(vm.runInContext('parseTimestamp("09:30:00.000000000001")',context),34200000000000001n);
assert.equal(vm.runInContext('parseTimestamp("23:59:59.999999999999")',context),86399999999999999n);
for(const invalid of ['24:00:00','09:60:00','09:30:60','09:30:00.1234567890123'])assert.equal(vm.runInContext('parseTimestamp',context)(invalid),null);
get('seek-time').value='09:30:00.000000000001';get('seek-mode').value='at';get('seek').click();assert.equal(Number(get('position').value),2);
console.log('Clock-formatted queries retain exact picoseconds and reject invalid clock values.');

get('source-row').value='0004';get('jump-row').click();assert.equal(Number(get('position').value),4);
get('source-row').value='9007199254740993000';get('jump-row').click();assert.equal(Number(get('position').value),4);assert(get('seek-status').textContent.includes('outside'));
get('source-row').value='1.5';get('jump-row').click();assert(get('seek-status').textContent.includes('integer'));
console.log('Exact source-row jumps reject out-of-window and fractional indices without moving.');

const before=Array(40).fill(0),after=before.slice();after[3]=12;after[38]=-999999999;
const differences=vm.runInContext('changedFields',context)({depth:before},{depth:after});assert.equal(differences.length,2);assert.equal(differences[0].field,'Bid size');assert.equal(differences[1].level,10);
get('position').value=0;get('position').handlers.input();assert.equal(get('changes').children.length,0);assert(get('changes-status').textContent.includes('No preceding'));
console.log('Snapshot differences retain raw sentinels and do not invent a prior window state.');

const quote=vm.runInContext('quoteState',context);
assert.equal(quote({depth:[100,1,101,1]}).status,'crossed');assert.equal(quote({depth:[100,1,100,1]}).status,'locked');assert.equal(quote({depth:[100,0,99,1]}).status,'unavailable');
const points=get('spread-chart').children.filter(node=>node.handlers.click);assert.equal(points.length,4);points[1].click();assert.equal(Number(get('position').value),2);
console.log('Spread plots flag quote states, omit empty quotes and preserve source-row selection.');

const stats=vm.runInContext('windowQuoteStats',context)([{depth:[101,1,99,1]},{depth:[100,1,100,1]},{depth:[99,1,100,1]},{depth:[101,0,99,1]}]);
assert.equal(stats.eligible,2);assert.equal(stats.minimum,0);assert.equal(stats.maximum,2);assert.equal(stats.mean,1);assert.equal(stats.counts.crossed,1);assert.equal(stats.counts.unavailable,1);
assert(get('window-stats').textContent.includes('3 picoseconds'));
console.log('Window diagnostics keep quote anomalies separate and preserve exact timestamp spans.');

get('export-depth').click();const depthCsv=downloaded.parts.join('');assert.equal(depthCsv.split('\r\n').length,12);assert(depthCsv.includes('"34200000000000001"'));assert(depthCsv.includes('"Ask price"'));
console.log('Depth CSV exports all ten raw levels with exact picosecond text.');

get('levels').value='1';get('levels').handlers.change();assert.equal(get('depth').children.length,1);assert.equal(get('depth-chart').children.length,5);assert(location.hash.includes('levels=1'));
get('export-depth').click();assert.equal(downloaded.parts.join('').split('\r\n').length,12);
location.hash='#row=2&levels=5';events.hashchange();assert.equal(get('depth').children.length,5);assert.equal(get('depth-chart').children.length,25);
location.hash='#row=2&levels=99';events.hashchange();assert.equal(get('depth').children.length,10);
console.log('Displayed depth controls restore safely without truncating exported source data.');

get('condition').value='unavailable';get('condition').handlers.change();assert.equal(get('window-index').children.length,1);assert.equal(Number(get('position').value),2);
get('window-index').children[0].children[0].children[0].click();assert.equal(Number(get('position').value),0);assert(location.hash.includes('condition=unavailable'));
get('condition').value='locked';get('condition').handlers.change();assert.equal(get('window-index').children.length,0);assert.equal(Number(get('position').value),0);
location.hash='#row=2&condition=normal&levels=5';events.hashchange();assert.equal(get('window-index').children.length,4);assert.equal(get('depth').children.length,5);
console.log('Quote-condition indices find anomalies, preserve the current selection and restore bookmarks.');


get('condition').value='normal';get('condition').handlers.change();get('export-quotes').click();
assert.equal(downloaded.parts.join('').split('\r\n').length,6);
assert(downloaded.parts.join('').includes('34200000000000001'));
assert(!downloaded.parts.join('').includes('unavailable'));
get('condition').value='locked';get('export-quotes').click();assert.equal(downloaded.parts.join('').split('\r\n').length,2);
console.log('Filtered quote CSV preserves exact timestamps and excludes non-matching conditions.');

const savedFrames=vm.runInContext('data.frames',context);
vm.runInContext('data.frames=Array.from({length:205},(_,index)=>({...data.frames[1],index}));id("condition").value="";id("position").value=0;indexPage=0;update();',context);
assert.equal(get('window-index').children.length,100);get('index-next').click();
assert.equal(get('window-index').children[0].children[0].children[0].textContent,100);
get('index-next').click();assert.equal(get('window-index').children.length,5);assert.equal(get('index-next').disabled,true);
get('window-index').children[4].children[0].children[0].click();assert.equal(Number(get('position').value),204);
get('export-quotes').click();assert.equal(downloaded.parts.join('').split('\r\n').length,207);
get('condition').value='unavailable';get('condition').handlers.change();assert.equal(get('window-index').children.length,0);assert.equal(get('index-previous').disabled,true);
vm.runInContext('data.frames=[]',context);vm.runInContext('data',context).frames=savedFrames;get('position').value=0;get('condition').value='';get('condition').handlers.change();
console.log('Paged quote indices reach matches beyond row 100 while complete exports remain uncapped.');

get('position').value=0;get('position').handlers.input();assert.equal(get('export-changes').disabled,true);
get('position').value=2;get('position').handlers.input();get('export-changes').click();
assert.equal(downloaded.parts.join('').split('\r\n').length,12);
assert(downloaded.parts.join('').includes('"34200000000000001","2","34200000000000001"'));
assert(downloaded.parts.join('').includes('"Ask size"'));
console.log('Stored-field difference exports retain both exact timestamps even when they tie.');

const emptyProfile=vm.runInContext('depthProfile({depth:Array(40).fill(0)})',context);
assert.equal(emptyProfile[9].imbalance,null);
get('levels').value='1';get('levels').handlers.change();assert.equal(get('profile').children.length,1);
get('export-profile').click();assert.equal(downloaded.parts.join('').split('\r\n').length,12);
const profile=vm.runInContext('depthProfile(data.frames[2])',context);assert.equal(profile[9].bid,165);assert.equal(profile[9].ask,165);assert.equal(profile[9].imbalance,0);
console.log('Cumulative depth profiles conserve all ten stored levels and leave empty imbalance undefined.');

let printed=0;context.window.print=()=>{printed++;};get('play').click();assert.notEqual(tick,null);
get('print-view').click();assert.equal(printed,1);assert.equal(tick,null);
assert(get('report-context').textContent.includes('Displayed depth: 1 levels'));
assert(get('report-context').textContent.includes('34200000000000001'));
console.log('Printable reports pause playback and identify exact snapshot, depth and index scope.');

get('position').value=1;get('position').handlers.input();get('pin-baseline').click();
get('position').value=4;get('position').handlers.input();assert.equal(get('baseline-changes').children.length,10);
assert(get('baseline-status').textContent.includes('Baseline row 1'));get('export-baseline').click();
assert(downloaded.parts.join('').includes('"Ask size","11","14","3"'));
get('position').value=1;get('position').handlers.input();assert.equal(get('baseline-changes').children.length,0);
get('clear-baseline').click();assert.equal(get('export-baseline').disabled,true);
console.log('Pinned baselines compare non-adjacent snapshots without changing archive data.');

const transitionRows=vm.runInContext('quoteTransitions(data.frames)',context);
assert.equal(transitionRows.reduce((n,r)=>n+r.count,0),4);assert.equal(transitionRows.reduce((n,r)=>n+r.tied,0),1);
assert.equal(vm.runInContext('quoteTransitions(data.frames.slice(0,1)).reduce((n,r)=>n+r.count,0)',context),0);
const syntheticStates=[{depth:[101,1,100,1],time_ps:'1'},{depth:[100,1,100,1],time_ps:'1'},{depth:[99,1,100,1],time_ps:'2'},{depth:[101,0,100,1],time_ps:'3'}];
const transitionFn=vm.runInContext('quoteTransitions',context),mixed=transitionFn(syntheticStates);
assert.equal(mixed.find(r=>r.from==='normal'&&r.to==='locked').tied,1);
assert.equal(mixed.find(r=>r.from==='crossed'&&r.to==='unavailable').count,1);
get('export-transitions').click();assert.equal(downloaded.parts.join('').split('\r\n').length,18);
console.log('Adjacent quote transitions conserve N-1 pairs and retain tied timestamps without inventing durations.');

get('export-snapshot').click();const fingerprintExport=JSON.parse(downloaded.parts.join(''));
assert.match(fingerprintExport.window_sha256,/^[0-9a-f]{64}$/);
assert(get('fingerprint').textContent.includes(fingerprintExport.window_sha256));
assert(fingerprintExport.fingerprint_scope.includes('not archive bytes'));
console.log('Snapshot exports and report identity retain the decoded-window content fingerprint.');


get('position').value=2;get('position').handlers.input();assert(get('tie-status').textContent.includes('position 2 of 2'));get('tie-first').click();assert.equal(Number(get('position').value),1);get('tie-last').click();assert.equal(Number(get('position').value),2);
get('export-ties').click();const groupExport=JSON.parse(downloaded.parts.join(''));assert.equal(groupExport.frames.length,2);assert.equal(groupExport.frames[0].index,1);assert.equal(groupExport.frames[1].time_ps,'34200000000000001');
get('position').value=4;get('position').handlers.input();assert.equal(get('tie-first').disabled,true);assert.equal(get('tie-last').disabled,true);
console.log('Timestamp-group navigation preserves tied source rows and stays inside exported boundaries.');

const gapFn=vm.runInContext('timestampGaps',context),exactGaps=gapFn([{index:0,time_ps:'1'},{index:1,time_ps:'1'},{index:2,time_ps:'9007199254740994'}]);assert.equal(exactGaps.pairs[0].gap,0n);assert.equal(exactGaps.pairs[1].gap,9007199254740993n);assert.equal(exactGaps.p90,9007199254740993n);assert.equal(exactGaps.bands.reduce((n,row)=>n+row.count,0),2);assert.equal(gapFn([{time_ps:'1'}]).p50,null);
get('export-gaps').click();assert.equal(downloaded.parts.join('').split('\r\n').length,6);
console.log('Timestamp gap diagnostics retain integers beyond Number precision and partition every cached adjacent pair.');

get('range-start').value='1';get('range-stop').value='3';const beforeRange=get('position').value;get('export-range').click();const subwindow=JSON.parse(downloaded.parts.join(''));assert.equal(subwindow.frames.length,2);assert.equal(subwindow.frames[0].index,1);assert.equal(subwindow.frames[1].depth.length,40);assert.equal(subwindow.parent_window_sha256,vm.runInContext('data.window_sha256',context));assert(!('window_sha256' in subwindow));assert.equal(get('position').value,beforeRange);
const validRangeDownload=downloaded;get('range-stop').value='9007199254740993';get('export-range').click();assert.equal(downloaded,validRangeDownload);assert(get('range-status').textContent.includes('outside'));
console.log('Subwindow exports keep exact bounds and source data without mislabelling parent fingerprints.');

const frequencyFn=vm.runInContext('fieldChangeFrequency',context),frequencyFrames=[0,12,8].map(value=>{const depth=Array(40).fill(0);depth[3]=value;return {depth};}),fieldFrequency=frequencyFn(frequencyFrames);assert.equal(fieldFrequency[3].increases,1);assert.equal(fieldFrequency[3].decreases,1);assert.equal(fieldFrequency[3].changed,2);assert.equal(fieldFrequency[0].unchanged,2);assert.equal(frequencyFn(frequencyFrames.slice(0,1))[3].rate,null);
get('change-fields').value='all';get('change-fields').handlers.change();assert.equal(get('change-frequency').children.length,40);get('export-change-frequency').click();assert.equal(downloaded.parts.join('').split('\r\n').length,42);
console.log('Stored-field frequencies classify every adjacent pair without inferring order events.');

const findingDepth=Array(40).fill(0);findingDepth.splice(0,12,100,10,90,10,99,10,91,10,0,5,80,-1);const findingsFn=vm.runInContext('depthFindings',context),findingRows=findingsFn({depth:findingDepth});assert.equal(findingRows.length,4);assert(findingRows.some(row=>row.check==='Ask price not increasing'));assert(findingRows.some(row=>row.check==='Bid price not decreasing'));assert.equal(findingsFn({depth:Array(40).fill(0)}).length,0);
assert(get('depth-check-status').textContent.includes('all ten levels'));get('export-depth-checks').click();assert(downloaded.parts.join('').includes('Window SHA-256'));
console.log('Limited depth checks surface raw inconsistencies without repairing empty levels or asserting complete validity.');

get('position').value=1;get('position').handlers.input();get('pin-baseline').click();get('position').value=2;get('position').handlers.input();get('levels').value='5';get('levels').handlers.change();get('condition').value='normal';get('condition').handlers.change();get('export-workspace').click();const savedWorkspace=JSON.parse(downloaded.parts.join(''));assert(!('frames' in savedWorkspace));
get('position').value=4;get('position').handlers.input();vm.runInContext('restoreWorkspace',context)(savedWorkspace);assert.equal(Number(get('position').value),2);assert.equal(get('levels').value,'5');assert(get('baseline-status').textContent.includes('Baseline row 1'));assert.equal(tick,null);
assert.throws(()=>vm.runInContext('restoreWorkspace',context)({...savedWorkspace,window_sha256:'wrong'}));assert.equal(Number(get('position').value),2);
assert.throws(()=>vm.runInContext('restoreWorkspace',context)({...savedWorkspace,view:{...savedWorkspace.view,row:'9007199254740993'}}));
console.log('Workspace round trips restore validated view settings only on the exact decoded window.');

get('position').value=1;get('position').handlers.input();get('position').value=4;get('position').handlers.input();get('undo-inspection').click();assert.equal(Number(get('position').value),1);assert.equal(get('levels').value,'5');assert(get('baseline-status').textContent.includes('Baseline row 1'));assert.equal(get('undo-inspection').disabled,true);
get('position').value=2;get('position').handlers.input();get('play').click();assert.notEqual(tick,null);get('undo-inspection').click();assert.equal(tick,null);assert.equal(Number(get('position').value),1);
console.log('Inspection undo restores source selection and baseline while pausing playback without tick history churn.');

const beforeFocus=get('position').value;get('inspection-focus').value='timing';get('inspection-focus').handlers.change();assert.equal(get('panel-timing-0').hidden,false);assert.equal(get('panel-quotes-0').hidden,true);assert.equal(get('position').value,beforeFocus);
get('inspection-focus').value='depth';get('inspection-focus').handlers.change();assert.equal(get('panel-depth-0').hidden,false);assert.equal(get('panel-timing-0').hidden,true);get('inspection-focus').value='all';get('inspection-focus').handlers.change();assert.equal(get('panel-quotes-0').hidden,false);
console.log('Inspection focus changes only section visibility while retaining source selection and full print reports.');
