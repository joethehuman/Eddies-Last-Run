const EddieSaves = (() => {
  // A file opened from disk must never import or overwrite a hosted playtest.
  const revision = globalThis.eddieOffline?.config.sha256;
  const key = revision ? "eddie-offline-" + revision : "eddie-playtest-sram";
  const primary = revision ? [key] : [key, "extram"];
  function record(bytes) {
    if (!Array.isArray(bytes) || bytes.length !== 8192 ||
        !bytes.every(n => Number.isInteger(n) && n >= 0 && n <= 255)) return -1;
    const data = new DataView(Uint8Array.from(bytes).buffer);
    let best = -1;
    for (const slot of [0, 7]) {
      const score = data.getUint32(slot + 1, true);
      const check = (score ^ ((score >>> 16) * 109) ^ 0x4d5e) & 0xffff;
      if (bytes[slot] === 0xe7 && score <= 99999999 &&
          data.getUint16(slot + 5, true) === check) best = Math.max(score, best);
    }
    return best;
  }
  const prefix = key + ":v1:";
  function companionNames(storage) {
    const names = [];
    for (let i = 0; i < storage.length; i++) {
      const name = storage.key(i);
      if (name?.startsWith(prefix)) names.push(name);
    }
    return names;
  }
  function validated(raw, name) {
    let bytes;
    try { bytes = JSON.parse(raw); } catch { return null; }
    const score = record(bytes);
    if (score < 0 || (name.startsWith(prefix) && name !== prefix + score)) return null;
    return {bytes, score};
  }
  function load(read, warn, storage, strict = false) {
    let highest = -1, bytes = null, source;
    const verified = [];
    const unavailable = "Save storage is unavailable. Records may last only this session.";
    let names = [];
    if (storage) {
      try { names = companionNames(storage); } catch (error) { if (strict) throw error; warn(unavailable); }
    }
    for (const name of [...primary, ...names]) {
      let raw;
      try { raw = read(name); } catch (error) { if (strict) throw error; warn(unavailable); continue; }
      if (raw === null) continue;
      const entry = validated(raw, name);
      if (!entry) {
        if (name === key) warn("The saved record could not be read.");
        continue;
      }
      if (name.startsWith(prefix)) verified.push(entry.score);
      if (entry.score > highest) {
        highest = entry.score;
        bytes = Uint8Array.from(entry.bytes);
        source = name;
      }
    }
    const migrate = bytes !== null && (source !== key ||
      (storage && (!verified.includes(highest) || verified.some(score => score < highest))));
    return {bytes, migrate: Boolean(migrate)};
  }
  function publish(storage, bytes) {
    const prior = load(name => storage.getItem(name), () => {}, storage, true);
    if (prior.bytes && record(Array.from(prior.bytes)) > record(bytes)) bytes = Array.from(prior.bytes);
    const score = record(bytes);
    if (score < 0) return;
    const raw = JSON.stringify(bytes);
    const name = prefix + score;
    // Separate score addresses let delayed writers publish without replacing a higher record.
    storage.setItem(name, raw);
    storage.setItem(key, raw);
    // Cleanup is optional after both writes succeed. Ignore concurrently removed entries.
    try {
      for (const other of companionNames(storage)) {
        if (other === name) continue;
        const entry = validated(storage.getItem(other), other);
        if (entry && entry.score < score) storage.removeItem(other);
      }
    } catch { /* A later successful flush or cold load can prune stale entries. */ }
  }
  return {key, load, record, publish};
})();
if (typeof module !== "undefined") module.exports = EddieSaves;
