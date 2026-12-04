import { appendFileSync, closeSync, mkdirSync, openSync, unlinkSync } from "node:fs";
import { createServer } from "node:net";
import { dirname, join } from "node:path";

// The environment the e2e hands to `debussy start`: the shell's, less what ties Debussy to another checkout or instance (`DEBUSSY_*`, a session's, and `VIRTUAL_ENV`).
export function cleanEnv(shell) {
  return Object.fromEntries(Object.entries(shell).filter(([name]) => !name.startsWith("DEBUSSY_") && name !== "VIRTUAL_ENV"));
}

// The key the console's `meta` shortcuts answer to in the browser the e2e drives: ⌘ on macOS, Ctrl elsewhere.
export function metaKey(platform = process.platform) {
  return platform === "darwin" ? "Meta" : "Control";
}

/** Whether nothing listens on `port` of the loopback. */
export function isFree(port) {
  return new Promise((resolve) => {
    const server = createServer().once("error", () => resolve(false)).once("listening", () => server.close(() => resolve(true)));
    server.listen(port, "127.0.0.1");
  });
}

/** A port nothing listens on, given by the system. */
export function freePort() {
  return new Promise((resolve, reject) => {
    const server = createServer().once("error", reject).once("listening", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
    server.listen(0, "127.0.0.1");
  });
}

/**
 * The gateway's and the console's ports of an e2e: those the environment names (`<prefix>_GATEWAY_PORT`, `<prefix>_CONSOLE_PORT`),
 * which must be free, else free ones. Another run on the machine may hold the fixed ports: its servers would answer for ours.
 */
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

/**
 * `f()` run while this process alone holds the lock at `path` (a file made exclusively): the shards of an e2e start their instance one at a
 * time, since every start of a checkout builds or swaps the one console it serves (`stack.reuse_console`). No `path`, no lock: a process run
 * alone. The runner gives each run a path of its own (`E2E_START_LOCK`), so that a lock a killed run left never holds the next one.
 */
export async function exclusive(path, f, every = 200) {
  if (!path) return f();
  mkdirSync(dirname(path), { recursive: true });
  for (;;) {
    try { closeSync(openSync(path, "wx")); break; } catch (e) { if (e.code !== "EEXIST") throw e; }
    await new Promise((r) => setTimeout(r, every));
  }
  try { return await f(); } finally { unlinkSync(path); }
}

const SIGNALS = { SIGHUP: 1, SIGINT: 2, SIGTERM: 15 };

/**
 * Runs `teardown` once when the process is killed by SIGTERM, SIGINT or SIGHUP, then exits 128+n: a `node:test` `after` does not run
 * when the run is killed, and what it would have removed stays (a `debussy-e2e-*` folder, a gateway). A SIGKILL runs no handler.
 */
export function onKilled(teardown) {
  let tidying;
  for (const [signal, n] of Object.entries(SIGNALS)) {
    process.on(signal, () => {
      tidying ??= Promise.resolve().then(teardown).catch((e) => console.error(e));
      tidying.then(() => process.exit(128 + n));
    });
  }
}

const toml = (text) => JSON.stringify(String(text));   // a JSON string is a TOML basic string

/**
 * A capture of the journey for the card's demo: `<key>-<side>[-<config>].png` in `$E2E_SHOTS`, and its `[[shots]]` entry in `manifeste.toml` there.
 * The journey says what to show; the harness says where: the side is `$E2E_SIDE` (`before` or `after`, required with `E2E_SHOTS`), the ref of a
 * `before` is `$E2E_REF`. It does nothing without `E2E_SHOTS`. It never writes a `commit`: the script of the recipe opens the manifest on it.
 */
export async function demoShot(page, { key, description, expect, config }) {
  const dir = process.env.E2E_SHOTS;
  if (!dir) return;
  const side = process.env.E2E_SIDE;
  if (side !== "before" && side !== "after") throw new Error(`E2E_SIDE must be "before" or "after" with E2E_SHOTS, not ${JSON.stringify(side)}`);
  const file = `${key}-${side}${config ? `-${config}` : ""}.png`;
  mkdirSync(dir, { recursive: true });
  // Taken once what is drawn has stopped moving (a dialog fades in): every animation ended, then a beat.
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => undefined))));
  await page.waitForTimeout(400);
  await page.screenshot({ path: join(dir, file) });
  const fields = { file, key, side, ref: process.env.E2E_REF, description, expect, config };
  const lines = Object.entries(fields).filter(([, v]) => v).map(([k, v]) => `${k} = ${toml(v)}`);
  appendFileSync(join(dir, "manifeste.toml"), `[[shots]]\n${lines.join("\n")}\n\n`);
}
