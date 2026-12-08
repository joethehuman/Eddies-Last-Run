const EddieSaves = (() => {
  const key = "eddie-playtest-sram";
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
  function load(read, warn) {
    let highest = -1, bytes = null, migrate = false;
    for (const name of [key, "extram"]) {
      let raw;
      try { raw = read(name); }
      catch { warn("Save storage is unavailable. Records may last only this session."); continue; }
      if (raw === null) continue;
      try {
        const parsed = JSON.parse(raw);
        const score = record(parsed);
        if (score > highest) {
          highest = score;
          bytes = Uint8Array.from(parsed);
          migrate = name !== key;
        } else if (score < 0 && name === key) {
          warn("The saved record could not be read.");
        }
      } catch { if (name === key) warn("The saved record could not be read."); }
    }
    return {bytes, migrate};
  }
  return {key, load, record};
})();
if (typeof module !== "undefined") module.exports = EddieSaves;
