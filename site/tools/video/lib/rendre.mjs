// The render: Remotion bundles the composition (remotion/), serves a language's stills, and renders the film to media/console-<lang>.mp4
// (H.264, yuv420p), its poster media/console-<lang>.jpg (the first plan's still) and its captions media/console-<lang>.vtt (legendes.json at
// the plans' times). Remotion's own ffmpeg does the encoding: nothing else to install. Chrome: Playwright's, if it is there, else Remotion's.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";
import { planTimes } from "../remotion/temps.mjs";

const CRF = 28;

export async function render({ lang, out, media, here }) {
  const timeline = JSON.parse(readFileSync(join(out, "timeline.json"), "utf8"));
  const captions = JSON.parse(readFileSync(join(here, "legendes.json"), "utf8"))[lang];
  if (captions.length !== timeline.plans.length) throw new Error(`${lang}: ${captions.length} captions for ${timeline.plans.length} plans`);
  console.log(`${lang}: bundling`);
  const serveUrl = await bundle({ entryPoint: join(here, "remotion", "index.jsx"), publicDir: join(out, "shots") });
  const inputProps = { timeline };
  const composition = await selectComposition({ serveUrl, id: "console", inputProps });
  const mp4 = join(media, `console-${lang}.mp4`);
  let last = -1;
  await renderMedia({
    serveUrl, composition, inputProps, codec: "h264", crf: CRF, pixelFormat: "yuv420p", x264Preset: "slow", outputLocation: mp4, muted: true,
    imageFormat: "png", concurrency: 4,
    onProgress: ({ progress }) => { const p = Math.floor(progress * 10); if (p !== last) { last = p; process.stdout.write(`${lang}: render ${p * 10} %\r`); } },
  });
  console.log(`\n${lang}: ${mp4}`);
  await renderStill({ serveUrl, composition, inputProps, frame: 20, output: join(media, `console-${lang}.jpg`), imageFormat: "jpeg", jpegQuality: 80 });
  const times = planTimes(timeline);
  const ts = (s) => { const ms = Math.round(s * 1000); const h = Math.floor(ms / 3600000), m = Math.floor(ms / 60000) % 60, sec = Math.floor(ms / 1000) % 60; return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}.${String(ms % 1000).padStart(3, "0")}`; };
  const vtt = ["WEBVTT", "", ...times.flatMap(({ start, end }, i) => [`${i + 1}`, `${ts(start)} --> ${ts(end)}`, captions[i], ""])].join("\n");
  writeFileSync(join(media, `console-${lang}.vtt`), vtt);
  console.log(`${lang}: plans at ${times.map((t) => t.start.toFixed(2)).join(", ")}; total ${times.at(-1).end.toFixed(2)} s`);
  return times;
}

/** The page's chapters follow the film: src/script.js gets the plans' starts and the length (both languages must agree; build.py checks the .vtt). */
export function chapters(script, times) {
  const r = (x) => Math.round(x * 100) / 100;
  const text = readFileSync(script, "utf8");
  const next = text.replace(/const START = \[[^\]]*\];/, `const START = [${times.map((t) => r(t.start)).join(", ")}];`)
    .replace(/const TOTAL = [^;]*;/, `const TOTAL = ${r(times.at(-1).end)};`);
  if (next !== text) writeFileSync(script, next);
}
