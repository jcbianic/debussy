#!/usr/bin/env node
// The composition guide: the whole world at 3x with, drawn over it, what the windows people have really show.
//   node guide.mjs --scene scenes/current.svg.txt --out out/guide.png [--mode dark]
// Legend: the dimmed margins are what a 16:9 / 16:10 window NEVER shows (it sees about y 140..390). Green frame: the column every window shows,
// phones included (x 143..337, y 160..372): what must always be seen lives there. Red box: the stage of the waiting cartouche and of the door
// (bottom centre; it hides what is under it). Blue box: the column the hub's menu takes on a wide window (left). Yellow lines: the horizon and the moon's axis are yours to place.
import { readFileSync } from "node:fs";
import { chromium } from "./lib/browser.mjs";
import { pageHtml } from "./lib/page.mjs";
const arg = (name, dflt) => { const i = process.argv.indexOf(`--${name}`); return i < 0 ? dflt : process.argv[i + 1]; };
const box = (x0, y0, x1, y1, css, label = "") => `<div style="position:fixed;z-index:2000;left:${x0 * 3}px;top:${y0 * 3}px;width:${(x1 - x0) * 3}px;height:${(y1 - y0) * 3}px;box-sizing:border-box;${css}"><span style="position:absolute;left:4px;top:2px;font:bold 13px monospace;color:#fff;background:#000a;padding:1px 4px">${label}</span></div>`;
const body = [
  box(0, 0, 480, 140, "background:#f003", "never seen on a 16:9 window (y < 140): bonus sky for tall windows"),
  box(0, 390, 480, 432, "background:#f003", "never seen on a 16:9 window (y > 390): bonus foreground for tall windows"),
  box(143, 160, 337, 372, "border:3px solid #3f6", "always seen, phones included"),
  box(180, 322, 300, 402, "border:3px solid #f44;background:#f442", "stage: cartouche / door"),
  box(0, 150, 105, 390, "border:3px solid #48f;background:#48f2", "hub menu (wide windows)"),
].join("");
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1296 }, deviceScaleFactor: 1 });
await page.setContent(pageHtml(readFileSync(arg("scene"), "utf8"), { mode: arg("mode", "dark"), motion: "still", ui: "none", world: true, body }));
await page.screenshot({ path: arg("out", "out/guide.png") });
await browser.close();
console.log(arg("out", "out/guide.png"));
