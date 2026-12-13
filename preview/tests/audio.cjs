// Exercise the player's real queue with a deterministic Web Audio clock.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const script = fs.readFileSync(require.resolve("../player/js/script.js"), "utf8");
const constants = script.slice(script.indexOf("const AUDIO_FRAMES"), script.indexOf("const MAX_UPDATE_SEC"));
const audio = script.slice(script.indexOf("class Audio {"), script.indexOf("Audio.ctx = new AudioContext()"));
for (const sampleRate of [44100, 48000, 96000]) {
  const played = [];
  const ctx = {
    sampleRate, currentTime: 0,
    createBuffer(channels, frames, rate) {
      assert.equal(rate, sampleRate);
      const tracks = Array.from({length:channels}, () => new Float32Array(frames));
      return {getChannelData: i => tracks[i]};
    },
    createBufferSource() {
      return {connect() {}, start(at) { played.push({at, buffer:this.buffer}); }};
    }
  };
  const {queue, frames} = vm.runInNewContext(constants + audio +
    "Audio.ctx = ctx; ({queue:Object.create(Audio.prototype), frames:AUDIO_FRAMES});",
    {ctx, vm:{volume:0.5}});
  queue.startSec = 0;
  queue.buffer = new Uint8Array(2 * frames);
  queue.buffer[0] = 255;
  queue.buffer[3] = 255;
  queue.pushBuffer();
  assert.equal(played.length, 0);
  queue.started = true;
  const duration = frames / sampleRate;
  for (let i = 1; i <= 250; i++) {
    ctx.currentTime = Math.ceil(i * duration * 60) / 60;
    queue.pushBuffer();
    assert.equal(played.length, i);
    const {at} = played[i-1];
    if (i === 1) assert.ok(at < 0.11 && at > ctx.currentTime);
    else assert.ok(Math.abs(at - played[i-2].at - duration) < 1e-9);
  }
  // Simulate a stall. A cassette transient at the start of the next
  // block must be present in both ears, at the correct sample offset.
  ctx.currentTime += 0.5;
  queue.pushBuffer();
  assert.equal(played.length, 251);
  const {at, buffer} = played.at(-1);
  assert.ok(at > ctx.currentTime && at < ctx.currentTime + 0.06);
  assert.deepEqual([...buffer.getChannelData(0).slice(0,2)], [0.5,0]);
  assert.deepEqual([...buffer.getChannelData(1).slice(0,2)], [0,0.5]);
  queue.pushBuffer();
  assert.equal(played.at(-1).at, at + duration);
}
console.log("Preview blocks stayed contiguous and kept the first attack after a stall at 44.1, 48 and 96 kHz.");
