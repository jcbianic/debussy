// What `instance.mjs` decides before it starts anything: the instance it writes, the environment it starts Debussy in, and the core it runs.
import { test } from "node:test";
import assert from "node:assert/strict";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { OWN_CORE, debussyCommand, instanceEnv, instanceToml } from "./instance.mjs";

test("the instance's definition is minimal: an id, a name and a version", () => {
  assert.match(instanceToml(), /^\[instance\]\nid = "apercu"\nname = "[^"\n]+"\nversion = "\d+\.\d+\.\d+"\n/);
});

test("Debussy starts from the shell's environment less DEBUSSY_*, with a throwaway runtime, the fakes and the instance's folder", () => {
  const env = instanceEnv({ PATH: "/usr/bin", DEBUSSY_HOME: "/other", VIRTUAL_ENV: "/v" }, "/tmp/debussy-apercu-x", "/e2e");
  assert.equal(env.PATH, "/usr/bin");
  assert.equal(env.VIRTUAL_ENV, undefined);
  assert.equal(env.DEBUSSY_HOME, undefined);
  assert.deepEqual(
    [env.DEBUSSY_INSTANCE, env.DEBUSSY_RUNTIME, env.DEBUSSY_CLAUDE, env.DEBUSSY_GH, env.DEBUSSY_VIBE],
    ["/tmp/debussy-apercu-x/instance", "/tmp/debussy-apercu-x/runtime", "/e2e/fake-claude.py", "/e2e/fake-gh.py", "/e2e/fake-vibe.py"],
  );
});

test("the throwaway instance runs the code of the core it is given, its own by default", () => {
  assert.equal(OWN_CORE, resolve(dirname(fileURLToPath(import.meta.url)), "..", ".."));
  assert.deepEqual(debussyCommand(undefined, ["card", "list"]), { command: "uv", args: ["run", "debussy", "card", "list"], cwd: OWN_CORE });
  assert.deepEqual(debussyCommand("/base/core", ["start"]), { command: "uv", args: ["run", "debussy", "start"], cwd: "/base/core" });
});

test("the Director's login is `apercu`, with a password the domain accepts (8 characters at least)", async () => {
  const { LOGIN, PASSWORD } = await import("./instance.mjs");
  assert.equal(LOGIN, "apercu");
  assert.ok(PASSWORD.length >= 8);
});

test("the throwaway instance never reaches Mistral: its API is a loopback address nothing answers at", () => {
  const env = instanceEnv({ PATH: "/usr/bin", DEBUSSY_MISTRAL_API: "https://api.mistral.ai/v1" }, "/tmp/debussy-apercu-x", "/e2e");
  assert.match(env.DEBUSSY_MISTRAL_API, /^http:\/\/127\.0\.0\.1:9\//);
});
