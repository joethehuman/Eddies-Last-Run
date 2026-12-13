import { createHash } from "node:crypto";
import { cp, mkdtemp, readFile, realpath, rm, writeFile } from "node:fs/promises";
import { createRequire, registerHooks } from "node:module";
import { homedir, tmpdir } from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { matchPlayerAudio } from "./handheld-audio.mjs";

const args = process.argv.slice(2);
const checkOnly = args[1] === "--check";
if (!args[0] || args.length > (checkOnly ? 2 : 1)) {
  throw new Error('Usage: node serve.mjs "/absolute/path/to/export" [--check]');
}

const bundle = await realpath(args[0]);
const config = JSON.parse(await readFile(path.join(bundle, "gbstudio.json"), "utf8"));
if (!/^rom\/[a-z\d_.-]+\.gbc?$/i.test(config.rom) ||
    !/^[a-f\d]{40}$/i.test(config.commit) || !/^[a-f\d]{64}$/i.test(config.sha256)) {
  throw new Error("Expected a review manifest with a ROM path, full source commit, and SHA-256.");
}
const hash = bytes => createHash("sha256").update(bytes).digest("hex");
if (hash(await readFile(path.join(bundle, config.rom))) !== config.sha256) {
  throw new Error("The cartridge on disk does not match the manifest.");
}

const pinnedPlugin = path.join(homedir(), ".codex/plugins/cache/openai-curated-remote/modretro-chromatic",
  "1.0.35+codex.distribution.a52c8d5e460b7c3ea22feee3");
const plugin = await realpath(process.env.MODRETRO_PLUGIN_ROOT || pinnedPlugin);
// The packaged MCP server bundles pngjs; the unbundled service imports it by name.
// Resolve that one dependency from the existing official GB Studio installation.
const gbStudio = path.join(homedir(), "Library/Application Support/modretro-chromatic/toolchain/.local/vendor/gb-studio");
const runtimeRequire = createRequire(path.join(gbStudio, "package.json"));
registerHooks({ resolve(specifier, context, nextResolve) {
  if (specifier === "pngjs") return nextResolve(pathToFileURL(runtimeRequire.resolve(specifier)).href, context);
  return nextResolve(specifier, context);
} });
const load = relative => import(pathToFileURL(path.join(plugin, relative)).href);
const { WebPreviewService } = await load("dist/web-preview.js");
const { CHROMATIC_PACKED_V2 } = await load("scripts/chromatic-runtime.mjs");
// Without hardware callbacks, the official service exposes no device operations.
const service = new WebPreviewService();
const staging = await mkdtemp(path.join(await realpath(tmpdir()), "eddie-plugin-player-"));
try {
  const exportRoot = path.join(staging, "export");
  const officialAssets = path.join(plugin, "dist/web-annotations");
  const playerAssets = path.join(staging, "player");
  await cp(bundle, exportRoot, { recursive: true });
  await cp(officialAssets, playerAssets, { recursive: true });
  // The handheld replaces pushBuffer for capture and mute. Match the
  // exported cartridge player's queue in this private copy of the adapter.
  const audioFile = path.join(playerAssets, "audio.js");
  const audio = matchPlayerAudio(await readFile(audioFile, "utf8"),
    await readFile(path.join(exportRoot, "js/script.js"), "utf8"));
  await writeFile(audioFile, audio);
  // Hand the pre-mounted official view to the plugin's unchanged control setup.
  const playerFile = path.join(playerAssets, "player.js");
  const player = await readFile(playerFile, "utf8");
  const mountCall = "const view = createPlayerView(canvas, document.title.trim());";
  if (player.split(mountCall).length !== 2) throw new Error("Unknown ModRetro player mount point.");
  const controlAdapter = `
    if (!player.keyFuncs) {
      player.keyFuncs = {};
      for (const [key, method] of Object.entries(INPUT_METHODS)) {
        player[method] = down => player.controls.set("handheld:" + key, down ? [key] : []);
        for (const alias of webConfig.customControls[key]) {
          player.keyFuncs[alias.toLowerCase()] = player[method];
        }
      }
      player.windowBlur = () => player.controls.clear();
    }
    const view = canvas.earlyModRetroView ?? createPlayerView(canvas, document.title.trim());
    canvas.earlyModRetroView = view;
  `;
  await writeFile(playerFile, player.replace(mountCall, controlAdapter)
    .replace("view.destroy();", "delete canvas.earlyModRetroView; view.destroy();"));
  const settings = structuredClone(config);
  if (!settings.customControls.select.includes("P")) settings.customControls.select.push("P");
  await writeFile(path.join(exportRoot, "gbstudio.json"), JSON.stringify(settings));
  const indexFile = path.join(exportRoot, "index.html");
  const original = await readFile(indexFile, "utf8");
  const shellLayout = `<style>
    :root { color-scheme: light; }
    body { background: #fff; margin: 0; }
    body > main { display: contents; }
    main > :is(header, .help, #controller, footer) { display: none !important; }
    main > #sound:not([hidden]) {
      position: fixed; bottom: 12px; left: 12px; z-index: 50;
      border: 1px solid #dadade; border-radius: 18px; padding: 7px 14px;
      color: #202024; background: white; font: 600 13px system-ui; cursor: pointer;
    }
    main:has([data-paused="true"], [data-muted="true"]) > #sound { display: none; }
    body:not(.codex-game-view-mounted) #game { visibility: hidden; }
    #saveStatus:not(:empty), body:not(.codex-game-view-mounted) #status:not([hidden]) {
      position: fixed; bottom: 12px; left: 12px; right: auto; z-index: 50;
    }
  </style>
  <link rel="preload" as="image" href="./codex-annotations/chromatic-codex.webp">
`;
  const earlyView = `<script type="module" blocking="render">
    import { createPlayerView } from "./codex-annotations/view.js";
    const canvas = document.getElementById("mainCanvas");
    canvas.earlyModRetroView = createPlayerView(canvas, document.title.trim());
    canvas.earlyModRetroView.setDeviceUnavailable("Physical device access is disabled.");
  </script>`;
  await writeFile(indexFile, original.replace("<head>", "<head>" + earlyView)
    .replace("</head>", shellLayout + "</head>"));
  const { url } = await service.start(exportRoot, {
    assetsRoot: playerAssets,
    deviceAssetsRoot: path.join(plugin, "assets/devices"),
    deviceAssetsFormat: CHROMATIC_PACKED_V2.format,
    romPath: config.rom,
    romSha256: config.sha256,
    sourceRevision: config.commit,
  });
  async function get(route) {
    const response = await fetch(new URL(route, url));
    if (!response.ok) throw new Error(`HTTP ${response.status} for ${route}`);
    return Buffer.from(await response.arrayBuffer());
  }
  const [index, rom, view, shell, servedAudio] = await Promise.all([
    get("./"), get(config.rom), get("codex-annotations/view.js"),
    get("codex-annotations/chromatic-codex.webp"),
    get("codex-annotations/audio.js"),
  ]);
  if (!index.toString().includes("codex-annotations/bridge.js") ||
      !view.toString().includes("createPlayerView") || servedAudio.toString() !== audio ||
      shell.toString("ascii", 8, 12) !== "WEBP" || hash(rom) !== config.sha256) {
    throw new Error("Could not verify the served cartridge and plugin player assets.");
  }
  if (checkOnly) {
    const { checkHandheldAudio } = await import("./tests/handheld-audio.mjs");
    const { mountAudioControl } = await import(pathToFileURL(audioFile).href);
    await checkHandheldAudio(mountAudioControl, exportRoot);
  }
  console.log(`Verified ${config.commit} · SHA-256 ${config.sha256}`);
  if (!checkOnly) {
    console.log(url);
    await new Promise(resolve => {
      process.once("SIGINT", resolve);
      process.once("SIGTERM", resolve);
    });
  }
} finally {
  await service.dispose();
  await rm(staging, { recursive: true, force: true });
}
