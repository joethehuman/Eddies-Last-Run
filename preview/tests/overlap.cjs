const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const EddieSaves = require("../player/js/saves.js");
const script = fs.readFileSync(require.resolve("../player/js/script.js"),"utf8");
const body = script.slice(script.indexOf("class VM {"),script.indexOf("const vm = new VM();"));
const mirror = EddieSaves.key, prefix = mirror + ":v1:";
function rom(score) {
  const b = Buffer.alloc(8192,255);
  b[7] = 0xe7;
  b.writeUInt32LE(score,8);
  b.writeUInt16LE((score ^ ((score >>> 16)*109) ^ 0x4d5e) & 65535,12);
  return Array.from(b);
}
const content = n => JSON.stringify(rom(n));
function fixture() {
  const db = new Map([[mirror,content(46)],["sentinel","foreign"],[prefix+"999","{}"],[prefix+"099",content(99)]]);
  const storage = {
    get length(){return db.size}, key(i){return [...db.keys()][i] ?? null},
    getItem(k){return db.get(k) ?? null},setItem(k,v){db.set(k,v)},removeItem(k){db.delete(k)}
  };
  function tab(score){
    const status={};
    const flush=vm.runInNewContext(body+"; VM.prototype.updateExtRam",{
      EddieSaves,localStorage:storage,emulator:{getExtRam:()=>rom(score)},$:()=>status
    });
    const state={extRamUpdated:true};
    return {flush:()=>flush.call(state),state,status};
  }
  const best=()=>EddieSaves.record(Array.from(EddieSaves.load(k=>storage.getItem(k),()=>{},storage).bytes));
  return {db,storage,tab,best};
}
for(const [first,second] of [[100,200],[200,100],[200,200]]) {
  for(const point of ["read","write","prune"]) {
    const {tab,storage,db,best}=fixture();
    db.set(prefix+"46",content(46));
    const low=tab(first), high=tab(second);
    const method={read:"getItem",write:"setItem",prune:"removeItem"}[point];
    const original=storage[method];
    storage[method]=function(k,...args){
      if((point==="read"&&k==="extram")||(point==="write"&&k===prefix+first)||(point==="prune"&&k===prefix+"46")){
        storage[method]=original;
        high.flush();
      }
      return original.call(this,k,...args);
    };
    low.flush();
    assert.equal(best(),200);
    tab(100).flush();
    assert.equal(db.has(prefix+"100"),false);
    assert.equal(best(),200);
    assert.equal(db.get("sentinel"),"foreign");
    assert.equal(db.get(prefix+"999"),"{}");
    assert.equal(db.get(prefix+"099"),content(99));
  }
}
for(const src of [mirror,"extram"]){
  const {db,tab,best}=fixture();db.set(src,content(450));tab(200).flush();
  assert.equal(best(),450);assert.equal(db.get(src),content(450));assert.equal(db.get(prefix+"450"),content(450));
}
for(const denied of [prefix+"200",mirror]){
  const {db,storage,tab,best}=fixture();
  const writer=tab(200),set=storage.setItem;
  storage.setItem=function(k,v){if(k===denied)throw Error("quota");return set.call(this,k,v)};
  writer.flush();assert(writer.state.extRamUpdated);assert(writer.status.textContent.includes("Retry"));
  assert.equal(best(),denied===mirror?200:46);
  storage.setItem=set;writer.flush();assert(!writer.state.extRamUpdated);assert.equal(best(),200);
}
console.log("Two-VM flush interleavings at read, publication and cleanup, both orders, ties, stale flush, legacy, invalid keys and partial/failed publication passed.");
