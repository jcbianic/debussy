#!/usr/bin/env node
// A close look at the pixels: a rectangle of the WORLD (480x432 logical pixels), enlarged, in one mode, no cartouche.
//   node crop.mjs --scene scenes/current.svg.txt --rect 180,150,160,120 [--zoom 8] [--mode dark] [--motion still|animated] [--at 3.6] --out out/crop.png
import { readFileSync } from "node:fs";
import { chromium } from "./lib/browser.mjs";
import { pageHtml } from "./lib/page.mjs";
const arg = (name, dflt) => { const i = process.argv.indexOf(`--${name}`); return i < 0 ? dflt : process.argv[i + 1]; };
const [x, y, w, h] = arg("rect", "0,0,480,432").split(",").map(Number), zoom = Number(arg("zoom", "6")), motion = arg("motion", "still");
const browser = await chromium.launch();
// The world at 3x fills a 1440x1296 window; the device scale factor enlarges it further without smoothing (vector strokes on a crisp grid).
const page = await browser.newPage({ viewport: { width: 1440, height: 1296 }, deviceScaleFactor: zoom / 3 });
await page.setContent(pageHtml(readFileSync(arg("scene"), "utf8"), { mode: arg("mode", "dark"), motion, ui: "none", world: true }));
if (motion === "animated") await page.waitForTimeout(Number(arg("at", "3.6")) * 1000);
await page.screenshot({ path: arg("out", "out/crop.png"), clip: { x: x * 3, y: y * 3, width: w * 3, height: h * 3 } });
await browser.close();
console.log(arg("out", "out/crop.png"), `${w * zoom}x${h * zoom}`);
