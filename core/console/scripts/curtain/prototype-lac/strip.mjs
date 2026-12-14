#!/usr/bin/env node
// Motion, as a strip: N shots of one window, a step apart, side by side (animated mode), to read a flip-book, a twinkle, a drift.
//   node strip.mjs --scene scenes/current.svg.txt --rect 150,280,200,120 [--zoom 4] [--n 6] [--every 0.7] [--from 3.2] [--mode dark] --out out/strip.png
import { readFileSync, writeFileSync } from "node:fs";
import { chromium } from "./lib/browser.mjs";
import { pageHtml } from "./lib/page.mjs";
const arg = (name, dflt) => { const i = process.argv.indexOf(`--${name}`); return i < 0 ? dflt : process.argv[i + 1]; };
const [x, y, w, h] = arg("rect", "0,0,480,432").split(",").map(Number), zoom = Number(arg("zoom", "4")), n = Number(arg("n", "6")), every = Number(arg("every", "0.7")), from = Number(arg("from", "3.2"));
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1296 }, deviceScaleFactor: zoom / 3 });
await page.setContent(pageHtml(readFileSync(arg("scene"), "utf8"), { mode: arg("mode", "dark"), motion: "animated", ui: "none", world: true }));
await page.waitForTimeout(from * 1000);
const shots = [];
for (let i = 0; i < n; i++) { shots.push((await page.screenshot({ clip: { x: x * 3, y: y * 3, width: w * 3, height: h * 3 } })).toString("base64")); if (i < n - 1) await page.waitForTimeout(every * 1000); }
const sheet = await browser.newPage({ viewport: { width: 800, height: 600 } });
await sheet.setContent(`<style>body{margin:6px;background:#444;display:flex;flex-wrap:wrap;gap:6px}img{display:block}</style>${shots.map((s) => `<img src="data:image/png;base64,${s}">`).join("")}`);
await sheet.screenshot({ path: arg("out", "out/strip.png"), fullPage: true });
await browser.close();
console.log(arg("out", "out/strip.png"));
