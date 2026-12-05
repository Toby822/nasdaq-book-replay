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
const context={document:{getElementById(name){if(!elements.has(name))elements.set(name,new Element());return elements.get(name);},createElement:()=>new Element()}};
vm.createContext(context);
vm.runInContext(fs.readFileSync('results/explorer-demo.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1],context);
const get=name=>elements.get(name);
assert.equal(get('depth').children.length,10);
assert.equal(get('previous').disabled,true);
get('next').handlers.click();assert(get('time').textContent.includes('34200000000000001'));
get('next').handlers.click();assert(get('time').textContent.includes('Source row 2'));
get('position').value='4';get('position').handlers.input();assert.equal(get('next').disabled,true);
get('previous').handlers.click();assert(get('time').textContent.includes('Source row 3'));
console.log('Explorer DOM checks passed: depth levels, navigation, ties and precise timestamps.');
