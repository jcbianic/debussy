import { createServer } from "node:net";

// The environment the e2e hands to `debussy start`: the shell's, less what ties Debussy to another checkout or instance (`DEBUSSY_*`, a session's, and `VIRTUAL_ENV`).
export function cleanEnv(shell) {
  return Object.fromEntries(Object.entries(shell).filter(([name]) => !name.startsWith("DEBUSSY_") && name !== "VIRTUAL_ENV"));
}

// The key the console's `meta` shortcuts answer to in the browser the e2e drives: ⌘ on macOS, Ctrl elsewhere.
export function metaKey(platform = process.platform) {
  return platform === "darwin" ? "Meta" : "Control";
}

// An e2e test's own limit. The run's `--test-timeout` bounds a whole file: node runs each file in a process of its own, as one test of the run.
export const TEST_TIMEOUT = 120_000;

/** `node:test`'s `test`, each test bounded to `ms` unless its options say otherwise. */
export function bounded(test, ms = TEST_TIMEOUT) {
  return (name, options, fn) => (typeof options === "function" ? test(name, { timeout: ms }, options) : test(name, { timeout: ms, ...options }, fn));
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
