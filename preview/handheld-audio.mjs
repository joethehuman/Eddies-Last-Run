// Binjgb allocates padding beyond each valid stereo block. Its buffer
// capacity cannot tell the handheld how many frames to copy or schedule.
export function matchPlayerAudio(adapter, player) {
  for (const name of ["AUDIO_FRAMES", "AUDIO_LATENCY_SEC"]) {
    const declaration = new RegExp(`^const ${name} = [0-9]+(?:\\.[0-9]+)?;$`, "gm");
    const values = player.match(declaration);
    if (values?.length !== 1 || adapter.match(declaration)?.length !== 1) {
      throw new Error(`Could not match the handheld and player settings for ${name}.`);
    }
    adapter = adapter.replace(declaration, values[0]);
  }
  // Keep the first block after a stall, including the attack of a note.
  // Preserve the official capture, gain, mute and source cleanup paths.
  const underrun = /if \(audio\.startSec < nowSec\) \{(?:\s*\/\/[^\n]*)*\s*audio\.startSec = nowPlusLatency;\s*return;\s*\}/g;
  if (adapter.match(underrun)?.length !== 1) {
    throw new Error("Unknown handheld audio scheduling code.");
  }
  return adapter.replace(underrun, "if (audio.startSec < nowSec + 0.003) audio.startSec = nowPlusLatency;");
}
