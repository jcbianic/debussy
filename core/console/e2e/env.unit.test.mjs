// The e2e runs on the checkout it is launched from, whatever shell launches it: a session's environment never reaches `debussy start`.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { cleanEnv, metaKey } from "./env.mjs";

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
