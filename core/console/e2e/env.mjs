import { appendFileSync, mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { createServer } from "node:net";
import { join } from "node:path";

// The shell's environment, less what ties Debussy to another checkout or instance (`DEBUSSY_*`, a session's, and `VIRTUAL_ENV`). Several e2e share the machine (scripts/e2e.mjs):
// what the others load holds no job of an instance's queue (`DEBUSSY_QUEUE_HOLD_AT`, ADR 0052). A gateway passes every half second, not every two: a test waits for its pass to find a board it wrote, a run
// that ended, a message to give (`DEBUSSY_GATEWAY_PASS`). It asks nothing outside the machine. Debussy's versions are read from a file, not from
// GitHub (`DEBUSSY_UPSTREAM`; with no answer, every page would log a 404): a git bundle, its header alone, one version that nothing that runs is behind. And nothing answers at the address of
// Mistral's API: the console's `look` of its allowance never reaches it (ADR 0020 D12).
export function cleanEnv(shell) {
  const kept = Object.entries(shell).filter(([name]) => !name.startsWith("DEBUSSY_") && name !== "VIRTUAL_ENV");
  return {
    ...Object.fromEntries(kept), DEBUSSY_QUEUE_HOLD_AT: "never", DEBUSSY_GATEWAY_PASS: "0.5", DEBUSSY_UPSTREAM: join(import.meta.dirname, "upstream.bundle"), DEBUSSY_MISTRAL_API: "http://127.0.0.1:9/v1",
  };
}

/** A browser of the e2e. It reaches this machine alone: the door draws a page of Spotify (`CurtainMusic.vue`), which now and then wrote an error of its own in the console, and a test took it for ours. Nothing answers at this proxy, and the shell's own is not asked.
 *  A load of its pages (`goto`, `reload`, `goBack`, `goForward`) returns once the console listens: what the server drew looks ready before, but a click made then is lost and what is typed is emptied, on a slow machine first. A load that says what it waits for (`waitUntil`) returns then.
 *  A wait gives up after 60 s: a page may rest 30 s between two reads (`LEDGER_QUIET_MS`), which is Playwright's own limit. */
export async function launched(type) {
  const browser = await type.launch({ proxy: { server: "http://127.0.0.1:9", bypass: "127.0.0.1" } });
  const newContext = browser.newContext.bind(browser);
  browser.newContext = async (...options) => {   // `browser.newPage` makes its context here too
    const context = await newContext(...options);
    context.setDefaultTimeout(60_000);
    context.on("page", listening);
    return context;
  };
  return browser;
}

function listening(page) {
  for (const load of ["goto", "reload", "goBack", "goForward"]) {
    const loaded = page[load].bind(page);
    page[load] = async (...args) => {
      const answer = await loaded(...args);
      if (!args.at(-1)?.waitUntil) await page.waitForFunction(() => !document.getElementById("__nuxt") || window.useNuxtApp?.().isHydrating === false);
      return answer;
    };
  }
}

// The key the console's `meta` shortcuts answer to in the browser the e2e drives: ⌘ on macOS, Ctrl elsewhere.
export function metaKey(platform = process.platform) {
  return platform === "darwin" ? "Meta" : "Control";
}

export function isFree(port) {
  return new Promise((resolve) => {
    const server = createServer().once("error", () => resolve(false)).once("listening", () => server.close(() => resolve(true)));
    server.listen(port, "127.0.0.1");
  });
}

const given = new Set();

/** A port nobody listens on, never one this process was given before: whoever asked for it may not listen there yet, and the system would give it again. */
export function freePort() {
  return new Promise((resolve, reject) => {
    const server = createServer().once("error", reject).once("listening", () => {
      const { port } = server.address();
      server.close(() => { resolve(given.has(port) ? freePort() : port); given.add(port); });
    });
    server.listen(0, "127.0.0.1");
  });
}

/** The ports an e2e names (`<prefix>_GATEWAY_PORT`, `<prefix>_CONSOLE_PORT`) must be free, else free ones: another run on the machine may hold the fixed ports, and its servers would answer for ours. */
export async function e2ePorts(prefix, shell = process.env) {
  const named = { gateway: shell[`${prefix}_GATEWAY_PORT`], console: shell[`${prefix}_CONSOLE_PORT`] };
  const ports = {};
  for (const [which, value] of Object.entries(named)) {
    if (value === undefined) { ports[which] = await freePort(); continue; }
    ports[which] = Number(value);
    if (!(await isFree(ports[which]))) throw new Error(`the ${which} port ${value} (${prefix}_${which.toUpperCase()}_PORT) is already in use: another run holds it`);
  }
  return ports;
}

/** Resolves once each of `urls` answers, `start` being the `debussy start` that brings them up, and rejects as soon as it has ended: its output says why. The first start of a checkout builds the console, and another waits for it: five minutes. */
export async function up(start, ...urls) {
  for (const url of urls) {
    for (let i = 0; !(await fetch(url, { headers: { connection: "close" } }).then((r) => r.ok, () => false)); i++) {   // no socket is kept: the gateway closes an idle one after 5 s, and a request put on it after a synchronous command would fail
      if (start.exitCode !== null || start.signalCode) throw new Error(`\`debussy start\` ended (${start.signalCode ?? start.exitCode}) before ${url} answered`);
      if (i === 1500) throw new Error(`${url} does not answer`);
      await new Promise((r) => setTimeout(r, 200));
    }
  }
}

/** Nothing the page asked is under way: waited for before an act that takes away what it reads (a read that met it gone would be a 404 in the browser's console), before the server is cut (an answer that
 *  came after the first failed read would say that it is there, and no other read fails for 10 s), and before a page is left when what moves next is counted. `button`: the act's, pressed in the very task
 *  that sees it: a tick of the page's polls between the two would send such a read. */
export const answered = (page, button) => page.waitForFunction((button) => {
  if (Object.values(window.useNuxtApp()._asyncData).some((read) => read?.status.value === "pending")) return false;
  if (button) document.querySelector(button).click();
  return true;
}, button);

/** What the page just loaded declares it reads (`reads`, in its meta), by key: whether a composable of the page holds it, and whether the server handed it, which waits for a moment only: a busy machine may pass it. */
export const declared = (page) => page.evaluate(() => {
  const app = window.useNuxtApp(), to = app.$router.currentRoute.value;
  const given = JSON.parse(document.getElementById("__NUXT_DATA__").textContent);   // the page's own words: what it was handed, before it read anything itself
  return app.runWithContext(() => to.meta.reads?.(to) ?? []).map(({ key }) => ({ key, held: (app._asyncData[key]?._deps ?? 0) > 0, given: given.some((said) => said?.[key] >= 0) }));
});

/** Resolves once every one of `procs` has ended, after `most` ms at the latest. Their end is heard when the loop turns: read right after a synchronous command, `exitCode` still says that they run. */
export function ended(procs, most = 3000) {
  const ends = procs.map((p) => p.exitCode !== null || p.signalCode !== null || new Promise((done) => p.once("exit", done)));
  return Promise.race([Promise.all(ends), new Promise((done) => setTimeout(done, most).unref())]);
}

/** Keys pressed one after the other, with no round trip between them: a chord (`g`, then a letter) is let go after 800 ms. */
export const pressed = (page, ...keys) => Promise.all(keys.map((k) => page.keyboard.press(k)));

const SIGNALS = { SIGHUP: 1, SIGINT: 2, SIGTERM: 15 };

/** A `node:test` `after` does not run when the run is killed, and what it would have removed stays (a `debussy-e2e-*` folder, a gateway): runs `teardown` once on SIGTERM, SIGINT or SIGHUP, then exits 128+n. A SIGKILL runs no handler. */
export function onKilled(teardown) {
  let tidying;
  for (const [signal, n] of Object.entries(SIGNALS)) {
    process.on(signal, () => {
      tidying ??= Promise.resolve().then(teardown).catch((e) => console.error(e));
      tidying.then(() => process.exit(128 + n));
    });
  }
}

/** Removes the folder of an instance that is stopped, though a run may still write in it: a run outlives its gateway, and its supervisor writes how it ended among the logs. Node's own `maxRetries` lists the folder once, and never gets past a file born since. */
export async function putAway(dir, remove = rmSync) {
  for (let left = 50; ; left -= 1) {
    try { return remove(dir, { recursive: true, force: true }); } catch (e) { if (e.code !== "ENOTEMPTY" || !left) throw e; }
    await new Promise((r) => setTimeout(r, 100));
  }
}

const toml = (text) => JSON.stringify(String(text));   // a JSON string is a TOML basic string

/** `<key>-<side>[-<config>].png` in `$E2E_SHOTS` and its `[[shots]]` entry in `manifeste.toml`. The side is `$E2E_SIDE` (`before` or `after`, required with `E2E_SHOTS`), the ref of a `before` is `$E2E_REF`. It does nothing without `E2E_SHOTS`, and never writes a `commit`: the recipe's script opens the manifest on it. */
export async function demoShot(page, { key, description, expect, config }) {
  const dir = process.env.E2E_SHOTS;
  if (!dir) return;
  const side = demoSide();
  const file = `${key}-${side}${config ? `-${config}` : ""}.png`;
  mkdirSync(dir, { recursive: true });
  // Taken once what is drawn has stopped moving (a dialog fades in): every animation ended, then a beat.
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => undefined))));
  await page.waitForTimeout(400);
  await page.screenshot({ path: join(dir, file) });
  shotEntry(dir, { file, key, side, description, expect, config });
}

function shotEntry(dir, { file, key, side, description, expect, config }) {
  const fields = { file, key, side, ref: process.env.E2E_REF, description, expect, config };
  const lines = Object.entries(fields).filter(([, v]) => v).map(([k, v]) => `${k} = ${toml(v)}`);
  appendFileSync(join(dir, "manifeste.toml"), `[[shots]]\n${lines.join("\n")}\n\n`);
}

function demoSide() {
  const side = process.env.E2E_SIDE;
  if (side !== "before" && side !== "after") throw new Error(`E2E_SIDE must be "before" or "after" with E2E_SHOTS, not ${JSON.stringify(side)}`);
  return side;
}

const recordings = [];   // the folders `demoRecording` made: the raw videos are gone once `demoClip` saved them, the folders go when the run ends
process.on("exit", () => { for (const d of recordings) rmSync(d, { recursive: true, force: true }); });

/** With `E2E_SHOTS` the options gain `recordVideo` (Playwright records only from the creation of the context, which is why `demoClip` is a second call); without it they are returned as they are. */
export function demoRecording(options = {}) {
  if (!process.env.E2E_SHOTS) return options;
  const dir = mkdtempSync(join(tmpdir(), "debussy-recording-"));
  recordings.push(dir);
  return { ...options, recordVideo: { dir, size: options.viewport ?? { width: 1280, height: 720 } } };
}

/** `<key>-<side>[-<config>].webm` in `$E2E_SHOTS` and its `[[shots]]` entry. The page must belong to a context made with `demoRecording`; it is closed here (that finishes the video), so it is the last thing the journey does with it. It does nothing without `E2E_SHOTS`. */
export async function demoClip(page, { key, description, expect, config }) {
  const dir = process.env.E2E_SHOTS;
  if (!dir) return;
  const side = demoSide();
  const file = `${key}-${side}${config ? `-${config}` : ""}.webm`;
  mkdirSync(dir, { recursive: true });
  const video = page.video();
  await page.close();
  await video.saveAs(join(dir, file));
  await video.delete();
  shotEntry(dir, { file, key, side, description, expect, config });
}
