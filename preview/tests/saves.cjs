const {strict: assert} = require("node:assert");
const {key, load, record} = require("../player/js/saves.js");

function fixture(score, slot = 0) {
  const bytes = Buffer.alloc(8192, 255);
  bytes[slot] = 0xe7;
  bytes.writeUInt32LE(score, slot + 1);
  bytes.writeUInt16LE((score ^ ((score >>> 16)*109) ^ 0x4d5e) & 65535, slot + 5);
  return Array.from(bytes);
}
function check(scoped, generic, expected, migrate) {
  const values = new Map([[key,scoped],["extram",generic]]);
  const result = load(k => values.get(k) ?? null, () => {});
  assert.equal(result.bytes && record([...result.bytes]), expected);
  assert.equal(result.migrate,migrate);
}
const large = fixture(1234567,7);
large.splice(0,7,0xe7,12,0,0,0,0,0); // Torn first slot, valid second.
const good = JSON.stringify(large);
const low = JSON.stringify(fixture(46));
check(low,good,1234567,true);
check(good,low,1234567,false);
for (const invalid of ["{","{}", "[255]", JSON.stringify(Array(8192).fill(999)), JSON.stringify(fixture(100000000))]) {
  check(invalid,good,1234567,true);
  check(low,invalid,46,false);
  check(invalid,invalid,null,false);
}
check(null,JSON.stringify(Array(8192).fill(0)),null,false);
assert.equal(load(() => {throw Error("denied")}, () => {}).bytes,null);
console.log("SRAM slot, checksum, value range, malformed, legacy priority and denied-read fixtures passed.");
