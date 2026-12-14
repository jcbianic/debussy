#!/usr/bin/env node
// Renders a scene file in the real curtain, at the windows people have, in both modes, and writes a contact sheet.
//   node render.mjs --scene scenes/current.svg.txt --out out/current [--views desktop,fhd,laptop,small,tall,phone,world] [--modes dark,light]
//                   [--ui wait|none] [--motion still|animated] [--at 3.6] [--css extra.css] [--body extra.html] [--sheet 0|1]
// Views: world 1440x1296 (the whole 480x432 world at 3x, no crop), desktop 1440x900, fhd 1920x1080, laptop 1366x768, small 1280x720, tall 900x1100, phone 390x844.
// still: the image the "Still" setting and reduced motion show (instant). animated: waits --at seconds (the entry lasts 2.8 s) before the shot.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { chromium } from "./lib/browser.mjs";
import { pageHtml } from "./lib/page.mjs";
export const VIEWS = { world: [1440, 1296], desktop: [1440, 900], fhd: [1920, 1080], laptop: [1366, 768], small: [1280, 720], tall: [900, 1100], phone: [390, 844] };
const arg = (name, dflt) => { const i = process.argv.indexOf(`--${name}`); return i < 0 ? dflt : process.argv[i + 1]; };
if (import.meta.url === `file://${process.argv[1]}`) {
  const scene = readFileSync(arg("scene"), "utf8"), out = resolve(arg("out", "out/render"));
  const views = arg("views", "world,desktop,small,phone").split(","), modes = arg("modes", "dark,light").split(",");
  const ui = arg("ui", "wait"), motion = arg("motion", "still"), at = Number(arg("at", "3.6"));
  const css = arg("css") ? readFileSync(arg("css"), "utf8") : "", body = arg("body") ? readFileSync(arg("body"), "utf8") : "";
  mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const shots = [];
  await Promise.all(views.flatMap((v) => modes.map(async (mode) => {
    const [width, height] = VIEWS[v];
    const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
    await page.setContent(pageHtml(scene, { mode, motion, ui: v === "world" ? "none" : ui, world: v === "world", css, body }));
    if (motion === "animated") await page.waitForTimeout(at * 1000);
    const file = `${out}/${v}-${mode}.png`;
    await page.screenshot({ path: file });
    shots.push({ v, mode, file, width, height });
    await page.close();
  })));
  if (arg("sheet", "1") === "1") {
    // The contact sheet: every shot at a third (pixelated), labelled, on one image: an overview, not a proof of the pixels.
    shots.sort((a, b) => views.indexOf(a.v) - views.indexOf(b.v) || modes.indexOf(a.mode) - modes.indexOf(b.mode));
    const tiles = shots.map((s) => `<figure><img src="data:image/png;base64,${readFileSync(s.file).toString("base64")}" width="${Math.round(s.width / 3)}" height="${Math.round(s.height / 3)}"><figcaption>${s.v} ${s.width}x${s.height} ${s.mode}</figcaption></figure>`).join("");
    const page = await browser.newPage({ viewport: { width: 1500, height: 800 } });
    await page.setContent(`<style>body{margin:8px;background:#444;display:flex;flex-wrap:wrap;gap:8px;align-items:flex-start}figure{margin:0}img{display:block;image-rendering:pixelated}figcaption{font:11px monospace;color:#fff;padding:2px 0}</style>${tiles}`);
    await page.waitForLoadState("load");
    await page.screenshot({ path: `${out}/sheet.png`, fullPage: true });
    await page.close();
  }
  await browser.close();
  console.log(shots.map((s) => s.file).join("\n") + (arg("sheet", "1") === "1" ? `\n${out}/sheet.png` : ""));
}
