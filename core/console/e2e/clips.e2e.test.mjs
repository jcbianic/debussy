// The linked playback of a proof of clips in a real Chromium: one bar plays, seeks and pauses both sides, side by side and between commits.
// Clips are filmed by `filmed` (no ffmpeg). Never asserts two times equal, only within 0.3 s of each other (the drift the composable allows).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { demoClip, demoRecording, launched, onKilled } from "./env.mjs";
import { throwaway } from "./instance.mjs";
import { filmed } from "./webm.mjs";

const BOARD = "clipsy";
const TOML = `[board]
name = "Clips"
[[types]]
id = "work"
[[types.artifacts]]
id = "screens"
label = "Les parcours"
form = "captures"
[[states]]
id = "review"
label = "En revue"
`;
const SHOT = (file, side) => `[[shots]]\nfile = "${file}"\nkey = "parcours"\ndescription = "Le parcours"\nexpect = "Les deux clips se lisent ensemble."\nside = "${side}"\nref = "${side === "before" ? "v5" : "card-507"}"\n`;

// Of two lengths. Each ends by itself, long after a slow machine has seen both play.
const CLIPS = [["x-before.webm", [200, 80, 60], "before", 6], ["x-after.webm", [60, 160, 90], "after", 5]];

let instance, browser, folder, id;
const stopAll = async () => { await browser?.close(); await instance?.stop(); if (folder) rmSync(folder, { recursive: true, force: true }); };
onKilled(stopAll);

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}
function deposit(commit) {
  writeFileSync(join(folder, "m.toml"), `commit = "${commit}"\n${CLIPS.map(([name, , side]) => SHOT(name, side)).join("")}`);
  const r = instance.debussy("card", "artifact", "--id", id, "--type", "screens", "--file", join(folder, "m.toml"), ...CLIPS.flatMap(([name]) => ["--file", join(folder, name)]));
  assert.equal(r.status, 0, r.stderr);
}

before(async () => {
  instance = await throwaway({ core: process.env.E2E_CORE || undefined });   // the first `debussy start` builds the console
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), TOML);
  assert.equal(instance.adopt("board", BOARD).status, 0);
  await until("the board", () => instance.debussy("board", "show", "--id", BOARD));
  const created = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Un parcours à comparer", "--json"));
  id = String(JSON.parse(created.stdout).id);
  browser = await launched(chromium);
  folder = mkdtempSync(join(tmpdir(), "debussy-clips-"));
  await Promise.all(CLIPS.map(([name, rgb, , seconds]) => filmed(browser, join(folder, name), { seconds, rgb })));   // side by side: a clip takes its own length
  deposit("c0ffee1");
}, { timeout: 900_000 });
after(stopAll);

async function open() {
  const context = await browser.newContext({ viewport: { width: 1200, height: 900 } });
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/cards/${id}?vue=screens`);
  await page.locator("[data-test=card-captures]").waitFor();
  await page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await page.waitForFunction(() => { const v = document.querySelectorAll("[data-test=card-shots] video"); return v.length === 2 && [...v].every((e) => e.readyState >= 1); });
  return page;
}
const times = (page) => page.$$eval("[data-test=card-shots] video", (vs) => vs.map((v) => v.currentTime));
const paused = (page) => page.$$eval("[data-test=card-shots] video", (vs) => vs.map((v) => v.paused));
const seek = (page, seconds) => page.$eval("[data-test=card-clip-range]", (r, s) => { r.value = String(s); r.dispatchEvent(new Event("input", { bubbles: true })); }, seconds);

async function linked(page) {
  assert.equal(await page.locator("[data-test=card-clip-bar]").count(), 1);
  await page.locator("[data-test=card-clip-toggle]").click();
  await page.waitForFunction(() => {   // both play, and do not drift: read at once, as the shorter one ends by itself
    const [a, b] = document.querySelectorAll("[data-test=card-shots] video");
    return !a.paused && !b.paused && Math.min(a.currentTime, b.currentTime) > 0.3 && Math.abs(a.currentTime - b.currentTime) < 0.3;
  });
  await page.locator("[data-test=card-clip-toggle]").click();
  assert.deepEqual(await paused(page), [true, true], "pause stops both");
  await seek(page, 1);
  const [c, d] = await times(page);
  assert.ok(Math.abs(c - 1) < 0.3 && Math.abs(d - 1) < 0.3, `seek puts both at 1 s: ${c}, ${d}`);
}

test("507:C2 side by side, one bar plays, seeks and pauses both clips", { timeout: 120_000 }, async () => {
  const page = await open();
  await linked(page);
  await page.context().close();
});

test("507:C2 between two commits, the same bar acts on both", { timeout: 180_000 }, async () => {
  deposit("c0ffee2");
  const page = await open();
  const between = page.getByRole("button", { name: "Entre commits" });
  if (!(await between.count())) assert.fail(`no « Entre commits »; the bar offers ${JSON.stringify(await page.$$eval(".segmented button", (b) => b.map((x) => x.textContent)))} at ${page.url()}`);
  await between.click();
  await page.waitForFunction(() => { const v = document.querySelectorAll("[data-test=card-shots] video"); return v.length === 2 && [...v].every((e) => e.readyState >= 1); });
  await linked(page);
  await page.context().close();
});

test("507:T3 a journey that films itself produces clips the deposit accepts and the console shows", { timeout: 180_000 }, async () => {
  const shots = mkdtempSync(join(tmpdir(), "debussy-shots-"));
  const saved = { E2E_SHOTS: process.env.E2E_SHOTS, E2E_SIDE: process.env.E2E_SIDE, E2E_REF: process.env.E2E_REF };
  try {
    process.env.E2E_SHOTS = shots;
    for (const side of ["before", "after"]) {
      process.env.E2E_SIDE = side;
      process.env.E2E_REF = side === "before" ? "v5" : "";
      const context = await browser.newContext(demoRecording({ viewport: { width: 320, height: 200 } }));
      const page = await context.newPage();
      await page.setContent(`<body style="margin:0;background:${side === "before" ? "#c84" : "#4a8"}"><h1 id=t>0</h1>`);
      await page.evaluate(() => { const t0 = performance.now(); setInterval(() => { document.getElementById("t").textContent = ((performance.now() - t0) / 1000).toFixed(1); }, 50); });
      await page.waitForTimeout(1500);
      await demoClip(page, { key: "parcours", description: "Le parcours", expect: "Les deux clips se lisent ensemble." });   // closes the page: the video is finished
      await context.close();
    }
  } finally {
    for (const [k, v] of Object.entries(saved)) { if (v === undefined) delete process.env[k]; else process.env[k] = v; }
  }
  assert.deepEqual(readdirSync(shots).sort(), ["manifeste.toml", "parcours-after.webm", "parcours-before.webm"]);
  // The recipe opens the manifest on the commit; the journey does not write it.
  const manifest = join(shots, "manifeste.toml");
  writeFileSync(manifest, `commit = "c0ffee3"\n${readFileSync(manifest, "utf8")}`);
  const created = await until("the card", () => instance.debussy("card", "create", "--board", BOARD, "--title", "Un parcours filmé", "--json"));
  const card = String(JSON.parse(created.stdout).id);
  const r = instance.debussy("card", "artifact", "--id", card, "--type", "screens", "--file", manifest, "--file", join(shots, "parcours-before.webm"), "--file", join(shots, "parcours-after.webm"));
  assert.equal(r.status, 0, r.stderr);
  const context = await browser.newContext({ viewport: { width: 1200, height: 900 } });
  await instance.signIn(context);
  const page = await context.newPage();
  await page.goto(`${instance.url}/cards/${card}?vue=screens`);
  await page.waitForFunction(() => document.querySelectorAll("[data-test=card-shots] video").length === 2);
  await context.close();
  rmSync(shots, { recursive: true, force: true });
});
