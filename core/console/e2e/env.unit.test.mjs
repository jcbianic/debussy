// The e2e runs on the checkout it is launched from, whatever shell launches it: a session's environment never reaches `debussy start`.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createServer } from "node:net";
import { bounded, cleanEnv, e2ePorts, freePort, isFree, metaKey, TEST_TIMEOUT } from "./env.mjs";

const ENV_MJS = join(dirname(fileURLToPath(import.meta.url)), "env.mjs");

test("the environment of a session is removed, the rest of the shell is kept", () => {
  const shell = {
    DEBUSSY_HOME: "/other/checkout", DEBUSSY_RUNTIME: "/other/runtime", DEBUSSY_INSTANCE: "/other/instance",
    DEBUSSY_SESSION_ID: "s1", DEBUSSY_GATEWAY_PORT: "3001", VIRTUAL_ENV: "/other/.venv",
    PATH: "/usr/bin", HOME: "/home/someone",
  };
  assert.deepEqual(cleanEnv(shell), { PATH: "/usr/bin", HOME: "/home/someone" });
});

test("the e2e starts debussy from the cleaned environment, not from the shell's", () => {
  const source = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "sessions.e2e.test.mjs"), "utf8");
  assert.match(source, /\.\.\.cleanEnv\(process\.env\)/);
  assert.doesNotMatch(source, /\.\.\.process\.env/);
});

test("each e2e test has its own limit, 120 s unless its options say otherwise: the run's bounds a whole file", () => {
  const calls = [];
  const test = bounded((...args) => calls.push(args));
  const fn = () => {};
  test("plain", fn);
  test("skipped", { skip: true }, fn);
  test("longer", { timeout: 300_000 }, fn);
  assert.equal(TEST_TIMEOUT, 120_000);
  assert.deepEqual(calls, [["plain", { timeout: 120_000 }, fn], ["skipped", { timeout: 120_000, skip: true }, fn], ["longer", { timeout: 300_000 }, fn]]);
});

test("the meta key of the shortcuts is ⌘ on macOS and Ctrl elsewhere", () => {
  assert.equal(metaKey("darwin"), "Meta");
  assert.equal(metaKey("linux"), "Control");
});

test("the ports of an e2e are free ones when the environment names none", async () => {
  const ports = await e2ePorts("E2E", {});
  assert.notEqual(ports.gateway, ports.console);
  assert.ok(await isFree(ports.gateway) && await isFree(ports.console));
});

test("a port the environment names is kept when it is free, and refused when another run holds it", async () => {
  const port = await freePort();
  assert.deepEqual(await e2ePorts("E2E", { E2E_GATEWAY_PORT: String(port) }).then((p) => p.gateway), port);
  const server = createServer();
  await new Promise((resolve) => server.listen(port, "127.0.0.1", resolve));
  try {
    await assert.rejects(e2ePorts("E2E", { E2E_CONSOLE_PORT: String(port) }), /E2E_CONSOLE_PORT\) is already in use/);
  } finally {
    server.close();
  }
});

// A child registers `onKilled` over a teardown that removes its folder and counts its runs in a file beside it; it is sent `signal`.
async function killed(signal) {
  const root = mkdtempSync(join(tmpdir(), "onkilled-"));
  const folder = join(root, "work"), runs = join(root, "runs");
  writeFileSync(runs, "");
  const code = `import { mkdirSync, rmSync, appendFileSync } from "node:fs";
    import { onKilled } from ${JSON.stringify(ENV_MJS)};
    mkdirSync(${JSON.stringify(folder)});
    onKilled(async () => { await new Promise((r) => setTimeout(r, 50)); appendFileSync(${JSON.stringify(runs)}, "x"); rmSync(${JSON.stringify(folder)}, { recursive: true }); });
    console.log("ready"); setInterval(() => {}, 1000);`;
  const child = spawn(process.execPath, ["--input-type=module", "-e", code], { stdio: ["ignore", "pipe", "inherit"] });
  const exit = new Promise((resolve) => child.once("exit", (status, sig) => resolve({ status, sig })));
  await Promise.race([new Promise((resolve) => child.stdout.once("data", resolve)), exit]);   // ready, or already gone
  child.kill(signal);
  child.kill(signal);   // a second signal while it tidies must not tidy twice
  const done = await exit;
  const result = { ...done, folderLeft: existsSync(folder), runs: readFileSync(runs, "utf8").length };
  rmSync(root, { recursive: true, force: true });
  return result;
}

for (const [signal, status] of [["SIGTERM", 143], ["SIGINT", 130], ["SIGHUP", 129]]) {
  test(`a process killed by ${signal} tidies up once, then exits ${status}`, async () => {
    assert.deepEqual(await killed(signal), { status, sig: null, folderLeft: false, runs: 1 });
  });
}
