// What `instance.mjs` decides before it starts anything: the instance it writes, the environment it starts Debussy in, and the core it runs; and its proxy in front of a gateway.
import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer, request } from "node:http";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { OWN_CORE, debussyCommand, gatewayBehind, instanceEnv, instanceToml } from "./instance.mjs";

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

test("a proxy in front of the gateway counts its reads, holds back the late ones, and gives of a forced one what the test makes of the real answer", async () => {
  const gateway = createServer((req, res) => { res.setHeader("content-type", "application/json"); req.on("data", () => {}).on("end", () => res.writeHead(req.url === "/none" ? 404 : 200).end(JSON.stringify({ url: req.url, method: req.method }))); });
  await new Promise((done) => gateway.listen(0, "127.0.0.1", done));
  const front = await gatewayBehind(`http://127.0.0.1:${gateway.address().port}`, { late: ["/slow"], held: () => new Promise((done) => setTimeout(done, 80)) });
  try {
    // Not by `fetch`, which keeps its connection a while: the timer that ends it would outlive the test, and the next one's clock.
    const read = (path, { method = "GET", body } = {}) => new Promise((done, fail) => {
      request(`${front.url}${path}`, { method, agent: false }, async (res) => { done([res.statusCode, JSON.parse(Buffer.concat(await res.toArray()))]); }).on("error", fail).end(body);
    });
    assert.deepEqual(await read("/cards?all=true"), [200, { url: "/cards?all=true", method: "GET" }]);
    assert.deepEqual(await read("/cards", { method: "POST", body: "{}" }), [200, { url: "/cards", method: "POST" }]);
    front.forced["/cards"] = (body) => ({ ...body, forced: "é" });
    front.forced["/none"] = () => ({ never: true });
    assert.deepEqual(await read("/cards?all=true"), [200, { url: "/cards?all=true", method: "GET", forced: "é" }]);
    assert.equal((await read("/cards", { method: "POST", body: "{}" }))[1].forced, undefined, "an act goes through");
    assert.deepEqual(await read("/none"), [404, { url: "/none", method: "GET" }], "and so does a refusal");
    const from = Date.now();
    await read("/slow/one");
    assert.ok(Date.now() - from >= 75);
    assert.deepEqual(front.asked, ["/cards?all=true", "/cards?all=true", "/none", "/slow/one"]);
  } finally { front.stop(); gateway.close(); gateway.closeAllConnections(); }
});
