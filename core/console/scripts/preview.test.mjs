// What `preview.mjs` decides before it starts anything: its arguments, the instance it writes and the environment it starts Debussy in.
import { test } from "node:test";
import assert from "node:assert/strict";
import { PREVIEW_LOGIN, PREVIEW_PASSWORD, previewEnv, previewPort, previewToml } from "./preview.mjs";

test("the console port is read from --console-port", () => {
  assert.equal(previewPort(["--console-port", "53117"]), 53117);
});

test("a missing or malformed console port is refused, with the usage", () => {
  for (const argv of [[], ["--console-port", "x"], ["--console-port", "0"], ["--console-port", "70000"]]) {
    assert.throws(() => previewPort(argv), /usage: node scripts\/preview\.mjs --console-port <port>/);
  }
});

test("the instance's definition is minimal: an id, a name and a version", () => {
  assert.match(previewToml(), /^\[instance\]\nid = "apercu"\nname = "[^"\n]+"\nversion = "\d+\.\d+\.\d+"\n/);
});

test("Debussy starts from the shell's environment less DEBUSSY_*, with a throwaway runtime, the fakes and the instance's folder", () => {
  const env = previewEnv({ PATH: "/usr/bin", DEBUSSY_HOME: "/other", VIRTUAL_ENV: "/v" }, "/tmp/debussy-apercu-x", "/e2e");
  assert.equal(env.PATH, "/usr/bin");
  assert.equal(env.VIRTUAL_ENV, undefined);
  assert.equal(env.DEBUSSY_HOME, undefined);
  assert.deepEqual(
    [env.DEBUSSY_INSTANCE, env.DEBUSSY_RUNTIME, env.DEBUSSY_CLAUDE, env.DEBUSSY_GH, env.DEBUSSY_VIBE],
    ["/tmp/debussy-apercu-x/instance", "/tmp/debussy-apercu-x/runtime", "/e2e/fake-claude.py", "/e2e/fake-gh.py", "/e2e/fake-vibe.py"],
  );
});

test("the Director's login is `apercu`, with a password the domain accepts (8 characters at least)", () => {
  assert.equal(PREVIEW_LOGIN, "apercu");
  assert.ok(PREVIEW_PASSWORD.length >= 8);
});
