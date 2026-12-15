// Run the actual inline WASM player on the CLI. Mock the DOM, storage and Web Audio clock only.
const fs = require("node:fs"), vm = require("node:vm"), path = require("node:path");
const {webcrypto, createHash} = require("node:crypto");
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const [file, rom, symbols] = process.argv.slice(2);
const html = fs.readFileSync(file, "utf8");
const sha = data => createHash("sha256").update(data).digest("hex");
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
assert.equal(scripts.length, 5);
assert.doesNotMatch(html, /<(?:script|link) [^>]*(?:href|src)=/);
const native = execFileSync(process.env.PY || "python3", ["-c",
  "import sys;from PIL import Image;sys.stdout.buffer.write(Image.open(sys.argv[1]).convert('RGBA').tobytes())",
  path.join(__dirname, "../player/dedication.png")]);
const rgba = new Uint8ClampedArray(native);
const cart = fs.readFileSync(rom);
const addresses = symbols && JSON.parse(fs.readFileSync(symbols));
const store = new Map([["extram", "unrelated"], ["eddie-playtest-sram", "untouched"]]);
let raf, blockCount = 0, audible = 0, last = 0, downloaded, failed;
const context = {
  state:"suspended", sampleRate:48000, currentTime:0, destination:{},
  addEventListener(){}, removeEventListener(){}, resume(){ this.state="running"; return Promise.resolve(); },
  createBuffer(n,size){ const data = Array.from({length:n}, () => new Float32Array(size)); return {getChannelData:i=>data[i]}; },
  createBufferSource(){
    return {connect(){},start(at){
      if (last) assert.ok(Math.abs(at-last-2048/48000) < 1e-8);
      last = at;
      const data = this.buffer.getChannelData(0);
      if (data.some(n=>n!==data[0])) audible++;
      blockCount++;
    }};
  }
};
function element(id) {
  const handlers = {};
  return {
    id, style:{}, classList:{toggle(){}}, focus(){}, decode(){return Promise.resolve();},
    remove(){ this.removed = true; },
    addEventListener(key,fn){ (handlers[key] ||= []).push(fn); },
    send(type, event={}){ for (const f of handlers[type] || []) f(event); },
    getContext(){return {
      drawImage(){}, getImageData(){return {data:rgba};},
      createImageData(w,h){return {data:new Uint8ClampedArray(w*h*4)};},
      putImageData(image){this.data=image.data;}
    };}
  };
}
const nodes = Object.fromEntries([...html.matchAll(/ id="([^"]+)"/g)].map(m=>[m[1],element(m[1])]));
const document = Object.assign(element("document"), {
  currentScript:{src:""}, createElement:element, getElementById:key=>nodes[key],
  querySelector:s=>s==="canvas" ? nodes.mainCanvas : nodes[s.slice(1)]
});
const world = Object.assign(element("window"),{
  document, Blob, crypto:webcrypto, atob, WebAssembly, performance, TextDecoder, TextEncoder,
  AbortController, location:{href:"file:///Play.html"}, navigator:{userAgent:"iPad",maxTouchPoints:0},
  URL:class extends URL {static createObjectURL(blob){downloaded=blob;return "blob:rom";}},
  console:{log(){},warn(){},error(e){failed=e;}}, setInterval(){},clearInterval(){},setTimeout,clearTimeout,
  requestAnimationFrame(fn){raf=fn;return 1;},cancelAnimationFrame(){}, AudioContext:function(){return context;},
  localStorage:{get length(){return store.size;},key(i){return Array.from(store.keys())[i];},
    getItem(k){assert.match(k,/^eddie-offline-/);return store.get(k)??null;},
    setItem(k,v){store.set(k,v);},removeItem(k){store.delete(k);}},
  fetch(){throw new Error("Offline player attempted to fetch");}
});
world.window=world;
vm.createContext(world);
const run = code=>vm.runInContext(code,world);
async function waitFor(test){
  for(let i=0;i<250&&!test();i++){
    await new Promise(resolve=>setTimeout(resolve,4));
    if(failed) throw failed;
  }
  assert.ok(test(),"Timed out waiting for player");
}
(async()=>{
  for(const script of scripts) run(script);
  await waitFor(()=>nodes.boot.textContent==="Play with sound");
  assert.ok(!raf);
  assert.equal(world.eddieOffline.config.sha256,sha(cart));
  assert.equal(sha(Buffer.from(await downloaded.arrayBuffer())),sha(cart));
  nodes.boot.send("click");
  await waitFor(()=>!!raf);
  const {module:core,e} = run("emulator");
  const screen = ()=>core._emulator_read_mem(e,addresses["game.screen"]);
  let frame = 0;
  function tick(n,expected) {
    while(n--) {
      context.currentTime = ++frame/60;
      raf(frame*1000/60);
      if (frame%60===0) run("vm.updateExtRam()");
    }
    if (addresses && expected!==undefined) assert.equal(screen(),expected,"screen at frame "+frame);
  }
  function tap(key,n,expected){
    const event={key,code:key,target:nodes.mainCanvas,preventDefault(){}};
    world.send("keydown",event);tick(3);world.send("keyup",event);tick(n-3,expected);
  }
  tick(90,0);
  assert.ok(nodes["opening-card"].removed);
  tick(340,0);
  tap("x",50,1);
  tap("x",60,0);
  tap("Enter",80,5);
  // Keep both pauses ahead of the earliest possible rift, regardless of
  // the opening seed. Spend the extra second checking the paused clock.
  tap("z",115,2);
  tap("Enter",55,3);
  const read = (key, size) => Array.from({length:size}, (_,i)=>
    core._emulator_read_mem(e,addresses["game."+key]+i));
  const hasClock = addresses && Number.isInteger(addresses["game.clock_phase"]);
  const time = () => [...read("run_time",6), ...read("clock_phase",4)];
  const paused = hasClock && time();
  tick(60,3);
  if (hasClock) assert.deepEqual(time(),paused);
  tap("Enter",50,2);
  if (hasClock) {
    assert.notDeepEqual(time(),paused);
    assert.equal(read("death_timer",1)[0],0);
  }
  tap("Enter",45,3);
  const finalTime = hasClock && time();
  tap("Backspace",180,4);
  if (hasClock) assert.deepEqual(time(),finalTime);
  tap("Enter",105,2);
  run("vm.updateExtRam()");
  nodes.volume.send("input",{target:{value:"25"}});
  assert.equal(run("vm.volume"),.25);
  assert.equal(store.get("extram"),"unrelated");
  assert.equal(store.get("eddie-playtest-sram"),"untouched");
  assert.ok(store.has("eddie-offline-"+sha(cart)));
  assert.ok(audible>200);
  console.log(frame+" display callbacks. Cartridge hash, opening card, "+audible+" sounding blocks of "+
    blockCount+", isolated save, volume"+(addresses?", guide, opening, run, pause, resume, quit and retry":"")+" passed.");
})().catch(err=>{console.error(err);process.exitCode=1;});
