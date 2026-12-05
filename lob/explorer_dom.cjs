// Test real explorer JavaScript against a minimal DOM, not a visual browser.
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
class Element {
  constructor(){this.value='0';this.children=[];this.handlers={};}
  append(...items){this.children.push(...items);}
  replaceChildren(...items){this.children=items;}
  setAttribute(){}
  addEventListener(name,fn){this.handlers[name]=fn;}
}
const elements=new Map();
const context={document:{getElementById(name){assert(ids.has(name), `Missing HTML control ${name}`);if(!elements.has(name))elements.set(name,new Element());return elements.get(name);},createElement:()=>new Element(),createElementNS:()=>new Element()}};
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
get('next').handlers.click();assert(get('time').textContent.includes('34200000000000001'));
get('next').handlers.click();assert(get('time').textContent.includes('Source row 2'));
get('position').value='4';get('position').handlers.input();assert.equal(get('next').disabled,true);
get('previous').handlers.click();assert(get('time').textContent.includes('Source row 3'));
console.log('Explorer DOM checks passed: depth levels, navigation, ties and precise timestamps.');

get('seek-time').value='34200000000000001';get('seek-mode').value='at';get('seek').handlers.click();
assert.equal(Number(get('position').value),2);
get('seek-mode').value='before';get('seek').handlers.click();assert.equal(Number(get('position').value),0);
get('seek-time').value='0';get('seek').handlers.click();assert(get('seek-status').textContent.includes('No matching'));
get('seek-time').value='1.2';get('seek').handlers.click();assert(get('seek-status').textContent.includes('integer'));
console.log('Exact BigInt seek, strict cutoff and invalid-input checks passed.');

vm.runInContext('data.frames[0].depth[0]=999800;data.frames[0].depth[1]=10;id("position").value=0;update();',context);
assert(get('quotes').textContent.includes('Crossed quotes'));
vm.runInContext('data.frames[0].depth[1]=0;update();',context);
assert(get('quotes').textContent.includes('unavailable'));
console.log('Best-quote, crossed-book and empty-side checks passed.');
