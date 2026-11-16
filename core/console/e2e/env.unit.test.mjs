// The e2e runs on the checkout it is launched from, whatever shell launches it: a session's environment never reaches `debussy start`.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createServer } from "node:net";
import { cleanEnv, e2ePorts, freePort, isFree, metaKey } from "./env.mjs";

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
