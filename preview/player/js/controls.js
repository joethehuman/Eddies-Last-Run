class PlayerControls {
  constructor(module, native, mapping, changePalette) {
    this.owners = new Map();
    this.held = new Set();
    this.abort = new AbortController();
    const listen = (el, type, fn) => el.addEventListener(type, fn, {signal:this.abort.signal, passive:false});
    this.apply = (key, down) => {
      const nativeKey = key === "a" || key === "b" ? key.toUpperCase() : key;
      module["_set_joyp_" + nativeKey](native, down);
      document.getElementById("controller_" + key)?.classList.toggle("btnPressed", down);
    };
    const keys = new Map();
    for (const [button, aliases] of Object.entries(mapping)) {
      for (const alias of aliases) keys.set(alias.toLowerCase(), button);
    }
    for (const type of ["keydown", "keyup"]) listen(window, type, event => {
      const owner = "key:" + (event.code || event.key.toLowerCase());
      if (type === "keyup") {
        this.set(owner, []);
        return;
      }
      if (event.repeat && !this.owners.has(owner)) return;
      if (event.metaKey || event.ctrlKey || event.altKey ||
          event.target.isContentEditable || event.target.closest?.("input,textarea,select")) return;
      const focusedControl = event.target.closest?.("button,a");
      if (focusedControl && (event.key === "Enter" || event.key === " ")) return;
      if ((event.key === "[" || event.key === "]") && !event.repeat) {
        changePalette(event.key === "]" ? 1 : -1);
        event.preventDefault();
        return;
      }
      const button = keys.get(event.key.toLowerCase());
      if (!button) return;
      this.active = true;
      this.set(owner, [button]);
      event.preventDefault();
    });
    for (const button of ["dpad","a","b","start","select"]) {
      const el = document.getElementById("controller_" + button);
      for (const type of ["touchstart","touchmove","touchend","touchcancel"]) listen(el,type,event => {
        for (const touch of event.changedTouches) {
          let controls = [];
          if (type === "touchstart" || type === "touchmove") {
            if (button === "dpad") {
              const rect = el.getBoundingClientRect();
              const x = 2 * (touch.clientX - rect.left) / rect.width - 1;
              const y = 2 * (touch.clientY - rect.top) / rect.height - 1;
              if (Math.max(Math.abs(x),Math.abs(y)) > 0.1) {
                controls = [Math.abs(x) > Math.abs(y) ? (x < 0 ? "left" : "right") : (y < 0 ? "up" : "down")];
              }
            } else controls = [button];
          }
          this.set("touch:" + touch.identifier, controls);
        }
        event.preventDefault();
      });
    }
    this.active = true;
    listen(window,"blur",() => { this.active=false; this.clear(); });
    listen(window,"focus",() => { this.active=true; });
    listen(document,"visibilitychange",() => { if (document.hidden) this.clear(); });
    listen(window,"gamepaddisconnected",event => this.set("pad:"+event.gamepad.index, []));
    this.poller = setInterval(() => this.poll(), 1000/120);
  }
  set(owner, keys) {
    const before = this.owners.get(owner);
    if (before?.length === keys.length && keys.every((key,i) => before[i] === key)) return;
    if (!before && !keys.length) return;
    if (keys.length) this.owners.set(owner,keys);
    else this.owners.delete(owner);
    const next = new Set(Array.from(this.owners.values()).flat());
    for (const key of this.held) if (!next.has(key)) this.apply(key,false);
    for (const key of next) if (!this.held.has(key)) this.apply(key,true);
    this.held = next;
  }
  clear() {
    for (const owner of this.owners.keys()) this.set(owner,[]);
  }
  poll() {
    if (!this.active || document.hidden) return;
    let pads;
    try { pads = navigator.getGamepads?.() || []; }
    catch { pads = []; }
    const seen = new Set();
    for (const pad of pads) {
      if (!pad || pad.connected === false) continue;
      const owner = "pad:"+pad.index;
      seen.add(owner);
      const standard = pad.mapping === "standard";
      const names = standard ? {0:"b",1:"a",8:"select",9:"start",12:"up",13:"down",14:"left",15:"right"}
                             : {0:"a",1:"b",2:"select",3:"start"};
      const keys = [];
      for (const [index,key] of Object.entries(names)) {
        if (pad.buttons[index]?.pressed || pad.buttons[index]?.value > 0.5) keys.push(key);
      }
      if (!standard) {
        const [x,y] = pad.axes;
        if (Math.abs(x)>0.2) keys.push(x<0?"left":"right");
        if (Math.abs(y)>0.2) keys.push(y<0?"up":"down");
      }
      this.set(owner,keys);
    }
    for (const owner of this.owners.keys()) {
      if (owner.startsWith("pad:") && !seen.has(owner)) this.set(owner,[]);
    }
  }
  destroy() { clearInterval(this.poller); this.abort.abort(); this.clear(); }
}
