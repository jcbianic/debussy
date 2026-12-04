// The console video of the site's home page, in one command (card 327), from site/tools/video/ after `npm install`:
//
//   node tourner.mjs --product <throwaway checkout of jcbianic/debussy at a nightly tag> --name <instance's name> --icon <png> --avatars <folder> --lang fr
//
// The demo instance's identity (the name the console shows, its icon, the agents' faces: one <face>.png per agent of lib/donnees.mjs) is
// given at the shoot and kept out of this repository: whose it is, and its rights, are the Director's to state.
// Options: --lang all (both, one after the other), --only seed|capture|render, --hold (keeps the instance up after the capture, or the
// seeding with --only seed, to work on it). DEBUSSY_GATEWAY_PORT is set to a free port, never a real instance's (lib/instance.mjs).
//
// For each language: a throwaway demo instance of that checkout (lib/instance.mjs), seeded with fictional cards (lib/semer.mjs), filmed by
// Playwright (lib/capter.mjs), removed; then Remotion edits the stills (cursor, camera, transitions) and renders media/console-<lang>.mp4, its
// poster media/console-<lang>.jpg and its captions media/console-<lang>.vtt, in site/media/ (from legendes.json, the captions the page shows
// too); the page's chapters (site/src/script.js, START and TOTAL) take the plans' times. Then `python3 -I site/src/build.py` checks the page
// against the files. Prerequisites: in the checkout, `uv sync` in core/ and `pnpm install` in core/console/ (its Playwright drives the
// capture); here, `npm install`. Nothing of this folder is installed by the product nor read by the site's build.
// The first `debussy start` of a checkout builds its console: a few minutes.
import { existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { startInstance } from "./lib/instance.mjs";
import { seed } from "./lib/semer.mjs";
import { capture, prepare } from "./lib/capter.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const { values: a } = parseArgs({ options: {
  product: { type: "string" }, hold: { type: "boolean", default: false }, lang: { type: "string", default: "all" }, only: { type: "string" },
  name: { type: "string" }, icon: { type: "string" }, avatars: { type: "string" },
} });
if (a.only !== "render") for (const o of ["product", "name", "icon", "avatars"]) if (!a[o]) throw new Error(`--${o} is required (see the head of tourner.mjs)`);
const product = a.product && resolve(a.product);
const langs = a.lang === "all" ? ["fr", "en"] : [a.lang];
const media = resolve(here, "..", "..", "media");
const out = (lang) => join(here, "out", lang);

for (const lang of langs) {
  if (a.only === "render") break;
  if (!["fr", "en"].includes(lang)) throw new Error(`--lang ${lang}: fr, en or all`);
  rmSync(out(lang), { recursive: true, force: true });
  mkdirSync(out(lang), { recursive: true });
  console.log(`${lang}: starting the demo instance of ${product}`);
  const inst = await startInstance({ product, work: out(lang), name: a.name, icon: resolve(a.icon), avatars: resolve(a.avatars), log: join(out(lang), "debussy.log") });
  const stop = async () => { await inst.stop(); };
  process.once("SIGINT", async () => { await stop(); process.exit(130); });
  try {
    console.log(`${lang}: seeding, on ${inst.url}`);
    const ids = await seed(inst, lang, join(here, "fixtures"));
    await prepare({ inst, product, lang, out: out(lang), fixtures: join(here, "fixtures"), ids });
    if (a.only === "seed") continue;
    console.log(`${lang}: capturing`);
    await capture({ inst, product, lang, out: out(lang), fixtures: join(here, "fixtures"), ids });
  } catch (e) {
    console.error(e);
    process.exitCode = 1;
  } finally {
    if (a.hold) {   // for working on the capture: the instance stays up, its coordinates in out/<lang>/instance.json, until Ctrl-C
      writeFileSync(join(out(lang), "instance.json"), JSON.stringify({ url: inst.url, instance: inst.instance, fake: inst.fake, gateway: inst.gateway }));
      console.log(`${lang}: held on ${inst.url} (Ctrl-C to stop)`);
      await new Promise(() => {});
    }
    await stop();
  }
  if (process.exitCode) process.exit(1);
}

if (a.only !== "capture" && a.only !== "seed") {
  const { render } = await import("./lib/rendre.mjs");
  mkdirSync(media, { recursive: true });
  const { chapters } = await import("./lib/rendre.mjs");
  const all = [];
  for (const lang of langs) {
    if (!existsSync(join(out(lang), "timeline.json"))) throw new Error(`${lang}: no capture in ${out(lang)}`);
    all.push(await render({ lang, out: out(lang), media, here }));
  }
  if (all.some((t) => JSON.stringify(t) !== JSON.stringify(all[0]))) throw new Error("the languages' films differ in their plans' times: shoot again");
  chapters(resolve(here, "..", "..", "src", "script.js"), all[0]);
}
