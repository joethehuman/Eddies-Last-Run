// Invoked by chromatic.mjs --check with the same adapter served to the browser.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import path from "node:path";

export async function checkHandheldAudio(mount, root) {
  const player = await readFile(path.join(root, "js/script.js"), "utf8");
  const frames = Number(player.match(/const AUDIO_FRAMES = (\d+);/)[1]);
  const latency = Number(player.match(/const AUDIO_LATENCY_SEC = ([\d.]+);/)[1]);
  for (const sampleRate of [44100, 48000, 96000]) {
    const played = [];
    const output = { gain: { setValueAtTime() {} }, connect() {}, disconnect() {} };
    const context = {
      state: "running", currentTime: 0, sampleRate,
      createGain: () => output,
      createBuffer(channels, count, rate) {
        assert.deepEqual([channels, count, rate], [2, frames, sampleRate]);
        const data = [new Float32Array(count), new Float32Array(count)];
        return { getChannelData: i => data[i] };
      },
      createBufferSource() {
        return {
          connect(node) { assert.equal(node, output); },
          start(at) { played.push({at, buffer:this.buffer}); this.onended(); },
          disconnect() {}
        };
      }
    };
    const audio = {
      // The core includes scratch space beyond its valid stereo samples.
      buffer: new Uint8Array(frames * 2 + 512), startSec: 0, sampleRate,
      started: true, pause() {}, resume() {}, pushBuffer() {}
    };
    audio.buffer[0] = audio.buffer[frames*2-1] = 255;
    const control = mount(audio, context);
    const duration = frames / sampleRate;
    for (let i = 1; i <= 480; i++) {
      context.currentTime = Math.ceil(i * duration * 60) / 60;
      audio.pushBuffer();
      assert.equal(played.length, i);
      const {at, buffer} = played.at(-1);
      const expected = i === 1 ? context.currentTime + latency : played[i-2].at + duration;
      assert.ok(Math.abs(at - expected) < 1e-9);
      assert.equal(buffer.getChannelData(0)[0], 0.5);
      assert.equal(buffer.getChannelData(1)[frames-1], 0.5);
    }
    context.currentTime += 0.5;
    audio.pushBuffer();
    assert.equal(played.length, 481);
    assert.equal(played.at(-1).at, context.currentTime + latency);
    for (const paused of [false, true]) {
      if (paused) audio.pause();
      else control.setMuted(true);
      const before = played.length;
      context.currentTime += 1;
      audio.pushBuffer();
      assert.equal(played.length, before);
      if (paused) audio.resume();
      else control.setMuted(false);
      audio.pushBuffer();
      assert.equal(played.length, before+1);
      assert.equal(played.at(-1).at, context.currentTime + latency);
    }
    control.dispose();
  }
  console.log("Handheld audio timing, stall recovery, mute and pause passed at 44.1, 48 and 96 kHz.");
}
