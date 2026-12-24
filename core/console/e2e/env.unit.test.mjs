// The e2e runs on the checkout it is launched from, whatever shell launches it: a session's environment never reaches `debussy start`.
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { EventEmitter } from "node:events";
import { existsSync, globSync, readdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createServer } from "node:net";
import { runInNewContext } from "node:vm";
import { answered, cleanEnv, demoClip, demoRecording, demoShot, e2ePorts, ended, freePort, isFree, launched, metaKey, pressed, putAway, up } from "./env.mjs";

const ENV_MJS = join(dirname(fileURLToPath(import.meta.url)), "env.mjs");

test("the environment of a session is removed, the rest of the shell is kept", () => {
  const shell = {
    DEBUSSY_HOME: "/other/checkout", DEBUSSY_RUNTIME: "/other/runtime", DEBUSSY_INSTANCE: "/other/instance",
    DEBUSSY_SESSION_ID: "s1", DEBUSSY_GATEWAY_PORT: "3001", VIRTUAL_ENV: "/other/.venv",
    PATH: "/usr/bin", HOME: "/home/someone",
  };
  assert.deepEqual(cleanEnv(shell), {
    PATH: "/usr/bin", HOME: "/home/someone",
    DEBUSSY_QUEUE_HOLD_AT: "never", DEBUSSY_GATEWAY_PASS: "0.5", DEBUSSY_UPSTREAM: join(dirname(ENV_MJS), "upstream.bundle"), DEBUSSY_MISTRAL_API: "http://127.0.0.1:9/v1",
  });
});

test("git reads the versions of Debussy in the e2e's file as in a repository: one, that nothing that runs is behind", () => {
  const { status, stdout } = spawnSync("git", ["ls-remote", "--tags", "--refs", cleanEnv({}).DEBUSSY_UPSTREAM], { encoding: "utf8" });
  assert.deepEqual([status, stdout.trim().split("\t")[1]], [0, "refs/tags/v0.0.0"]);
});

test("the e2e starts debussy from the cleaned environment, not from the shell's", () => {
  const source = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "sessions.e2e.test.mjs"), "utf8");
  assert.match(source, /\.\.\.cleanEnv\(process\.env\)/);
  assert.doesNotMatch(source, /\.\.\.process\.env/);
});

const E2E = globSync(["*.e2e.test.mjs", "*-case.mjs", "../../../extensions/*/e2e/*.e2e.test.mjs"], { cwd: dirname(ENV_MJS) }).map((file) => [file, readFileSync(join(dirname(ENV_MJS), file), "utf8")]);

test("every browser of the e2e is `launched`: it asks nothing of a third party, whose errors would be ours, and its loads return once the console listens", () => {
  const launches = E2E.flatMap(([file, source]) => [...source.matchAll(/[\w.]*\blaunch\w*\(/g)].map(([call]) => [file, call]));
  assert.deepEqual(E2E.filter(([file]) => file.endsWith(".test.mjs") && !launches.some(([by]) => by === file)).map(([file]) => file), []);
  assert.deepEqual(launches.filter(([, call]) => call !== "launched("), []);
});

/** A page of a browser `launched` over stubs, and what it did, in order. */
async function launchedPage() {
  const did = [];
  const loads = Object.fromEntries(["goto", "reload", "goBack", "goForward"].map((load) => [load, async () => { did.push(load); return `${load} answered`; }]));
  const page = { ...loads, waitForFunction: async (listens) => { did.push(listens); } };
  const context = Object.assign(new EventEmitter(), { setDefaultTimeout: (ms) => did.push(ms) });
  const browser = await launched({ launch: async ({ proxy }) => { did.push(proxy.bypass); return { newContext: async ({ locale }) => { did.push(locale); return context; } }; } });
  (await browser.newContext({ locale: "fr" })).emit("page", page);
  return { page, did };
}

test("a browser `launched` reaches this machine alone, and its waits outlast the 30 s a page may rest between two reads", async () => {
  assert.deepEqual((await launchedPage()).did, ["127.0.0.1", "fr", 60_000]);
});

test("a load returns once the console listens, or as soon as what it says it waits for", async () => {
  const { page, did } = await launchedPage();
  did.length = 0;
  assert.equal(await page.goto("/a", { timeout: 1 }), "goto answered");
  for (const load of ["reload", "goBack", "goForward"]) await page[load]();
  await page.goto("/a", { waitUntil: "commit" });
  assert.deepEqual(did.map((x) => (typeof x === "function" ? "listens" : x)), ["goto", "listens", "reload", "listens", "goBack", "listens", "goForward", "listens", "goto"]);
  const listens = (drawn, useNuxtApp) => runInNewContext(`(${did[1]})()`, { document: { getElementById: () => drawn }, window: { useNuxtApp } });   // its text alone, in a page, as Playwright has it run
  assert.deepEqual([listens({}), listens({}, () => ({ isHydrating: true })), listens({}, () => ({ isHydrating: false })), listens(null)], [false, false, true, true], "drawn by the server, being taken over, live, and a page that is not the console's");
});

// The limits a wait on a page gives itself, where and how many: each proves something. Any other is a guess at the machine's pace.
const LIMITS = {
  "sessions.e2e.test.mjs 20_000": 5,   // a change was heard: a page reads again by itself after 30 s only
  "sessions.e2e.test.mjs 90_000": 3, "shell.e2e.test.mjs 90_000": 1,   // a whole restart
  "sessions.e2e.test.mjs 3000": 1,   // a click tried again (`showTab`)
};

test("a wait on a page gives no limit of its own, but those that prove something", () => {
  const given = {};
  for (const [file, source] of E2E) for (const line of source.split("\n").filter((l) => !/\bspawnSync\(/.test(l))) {   // the stop of an instance, bounded
    for (const [, ms] of line.matchAll(/\btimeout: ?([\d_]+)/g)) {
      const at = `${basename(file)} ${ms}`;
      if (Number(ms.replaceAll("_", "")) < 120_000) given[at] = (given[at] ?? 0) + 1;   // a test's own limit, from there on
    }
  }
  assert.deepEqual(given, LIMITS);
});

test("every e2e test gives its own limit, its options spread with it: the runner bounds a whole file", () => {
  assert.ok(E2E.length > 0);
  const unbounded = E2E.flatMap(([file, source]) => source.split("\n")
    .map((line, i) => [line, `${file}:${i + 1}`])
    .filter(([line]) => /^\s*test\(/.test(line) && (!/\bEACH\b|\btimeout:/.test(line) || /\bEACH, \{/.test(line)))
    .map(([, at]) => at));
  assert.deepEqual(unbounded, []);
});

test("the meta key of the shortcuts is ⌘ on macOS and Ctrl elsewhere", () => {
  assert.equal(metaKey("darwin"), "Meta");
  assert.equal(metaKey("linux"), "Control");
});

test("a route whose handler asks the gateway first is taken back once it has answered: before, its answer is an error outside any test", () => {
  const taken = E2E.flatMap(([file, source]) => [...source.matchAll(/\.fetch\(\)[^]*?\.(unroute\w*\([^)]*\))/g)].map(([, how]) => [file, how]));
  assert.ok(taken.length > 0);
  assert.deepEqual(taken.filter(([, how]) => how !== 'unrouteAll({ behavior: "wait" })'), []);
});

test("a page has its answers once none of its reads is under way", async () => {
  let asked;
  await answered({ waitForFunction: async (f) => { asked = f; } });
  const says = (...states) => runInNewContext(`(${asked})()`, { window: { useNuxtApp: () => ({ _asyncData: Object.fromEntries(states.map((value, i) => [i, value && { status: { value } }])) }) } });
  assert.deepEqual([says("success", "error", "idle", undefined), says("success", "pending")], [true, false]);
});

test("the keys of a chord are pressed with no round trip between them", async () => {
  const sent = [];
  let done;
  const answered = new Promise((r) => { done = r; });
  const both = pressed({ keyboard: { press: (k) => { sent.push(k); return answered; } } }, "g", "h");
  assert.deepEqual(sent, ["g", "h"]);
  done();
  await both;
});

test("the ports of an e2e are free ones when the environment names none", async () => {
  const ports = await e2ePorts("E2E", {});
  assert.notEqual(ports.gateway, ports.console);
  assert.ok(await isFree(ports.gateway) && await isFree(ports.console));
});

test("a free port is given once: whoever asked for it first may not listen there yet", async () => {
  const ports = [];
  for (let i = 0; i < 1500; i++) ports.push(await freePort());   // the system draws among some 28 000, and would give one twice
  assert.equal(new Set(ports).size, ports.length);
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

test("a start is waited for until what it brings up answers, and no longer once it has ended", async () => {
  const start = spawn(process.execPath, ["-e", "process.stdin.resume()"], { stdio: ["pipe", "ignore", "inherit"] });
  const port = await freePort(), url = `http://127.0.0.1:${port}/`;
  let asked = "";
  const server = createServer((s) => s.once("data", (said) => { asked = String(said); s.end("HTTP/1.1 200 OK\r\ncontent-length: 0\r\nconnection: close\r\n\r\n"); }));
  const waited = up(start, url);
  server.listen(port, "127.0.0.1");
  await waited;
  assert.match(asked, /^connection: close\r$/im, "it leaves no socket behind, which the gateway would close under the next request");
  server.close();
  const lost = up(start, url);
  start.kill();
  await assert.rejects(lost, { message: `\`debussy start\` ended (SIGTERM) before ${url} answered` });
});

test("the end of what a run started is heard as it comes, and is waited for so long at most", async () => {
  const child = spawn(process.execPath, ["-e", "process.stdin.resume()"], { stdio: ["pipe", "ignore", "inherit"] });
  await ended([child], 10);
  assert.deepEqual([child.exitCode, child.signalCode], [null, null], "it goes on");
  child.kill();
  await ended([child], 600_000);
  assert.equal(child.signalCode, "SIGTERM");
  await ended([child], 600_000);   // ended before it is asked for
});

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

test("an instance's folder is put away though a run still writes in it, and what cannot be removed is said", async () => {
  const dir = mkdtempSync(join(tmpdir(), "putaway-")), refusing = (code) => () => { throw Object.assign(new Error(code), { code }); };
  let born = 2;   // files, while the folder goes
  await putAway(dir, (...args) => (born-- > 0 ? refusing("ENOTEMPTY")() : rmSync(...args)));
  assert.deepEqual([existsSync(dir), born], [false, -1]);
  await assert.rejects(putAway(dir, refusing("EACCES")), { code: "EACCES" });
});

const shooter = () => ({ evaluate: async () => {}, waitForTimeout: async () => {}, screenshot: async ({ path }) => writeFileSync(path, "x") });

async function withShots(value, run, options = {}) {
  const { side = "side" in options ? undefined : "after", ref } = options;
  const dir = mkdtempSync(join(tmpdir(), "demoshot-"));
  const saved = Object.fromEntries(["E2E_SHOTS", "E2E_SIDE", "E2E_REF"].map((k) => [k, process.env[k]]));
  const set = (k, v) => { if (v === undefined) delete process.env[k]; else process.env[k] = v; };
  set("E2E_SHOTS", value === "dir" ? dir : value); set("E2E_SIDE", side); set("E2E_REF", ref);
  try { return await run(dir); } finally {
    for (const [k, v] of Object.entries(saved)) set(k, v);
    rmSync(dir, { recursive: true, force: true });
  }
}

test("demoShot writes nothing without E2E_SHOTS", async () => {
  await withShots(undefined, async (dir) => {
    await demoShot(shooter(), { key: "boards", description: "d" });
    assert.deepEqual(readdirSync(dir), []);
  }, { side: undefined });
});

test("demoShot takes its side from E2E_SIDE and refuses any other", async () => {
  for (const side of ["before", "after"]) {
    await withShots("dir", async (dir) => {
      await demoShot(shooter(), { key: "k", description: "d" });
      assert.deepEqual(readdirSync(dir).sort(), [`k-${side}.png`, "manifeste.toml"]);
      assert.match(readFileSync(join(dir, "manifeste.toml"), "utf8"), new RegExp(`file = "k-${side}\\.png"\nkey = "k"\nside = "${side}"\n`));
    }, { side });
  }
  for (const side of [undefined, "", "During"]) {
    await withShots("dir", async (dir) => {
      await assert.rejects(demoShot(shooter(), { key: "k", description: "d" }), /E2E_SIDE/);
      assert.deepEqual(readdirSync(dir), []);
    }, { side });
  }
});

test("demoShot writes the ref E2E_REF gives, none without it", async () => {
  await withShots("dir", async (dir) => {
    await demoShot(shooter(), { key: "k", description: "d" });
    assert.match(readFileSync(join(dir, "manifeste.toml"), "utf8"), /side = "before"\nref = "abc1234"\n/);
  }, { side: "before", ref: "abc1234" });
  await withShots("dir", async (dir) => {
    await demoShot(shooter(), { key: "k", description: "d" });
    assert.doesNotMatch(readFileSync(join(dir, "manifeste.toml"), "utf8"), /ref/);
  });
});

test("demoShot waits for the animations to end before it shoots", async () => {
  await withShots("dir", async () => {
    const steps = [];
    const page = {
      evaluate: async () => { steps.push("animations"); },
      waitForTimeout: async () => { steps.push("beat"); },
      screenshot: async ({ path }) => { steps.push("shot"); writeFileSync(path, "x"); },
    };
    await demoShot(page, { key: "k", description: "d" });
    assert.deepEqual(steps, ["animations", "beat", "shot"]);
  });
});

test("demoShot writes the image and one [[shots]] entry per call, in order", async () => {
  await withShots("dir", async (dir) => {
    await demoShot(shooter(), { key: "boards", description: "The boards", expect: "a list", config: "dark" });
    await demoShot(shooter(), { key: "card", description: "A card" });
    assert.deepEqual(readdirSync(dir).sort(), ["boards-after-dark.png", "card-after.png", "manifeste.toml"]);
    const manifest = readFileSync(join(dir, "manifeste.toml"), "utf8");
    assert.deepEqual(manifest.match(/^\[\[shots\]\]$/gm), ["[[shots]]", "[[shots]]"]);
    assert.match(manifest, /file = "boards-after-dark\.png"\nkey = "boards"\nside = "after"\ndescription = "The boards"\nexpect = "a list"\nconfig = "dark"\n/);
    assert.match(manifest, /file = "card-after\.png"\nkey = "card"\nside = "after"\ndescription = "A card"\n(?!expect|config)/);
  });
});

test("a description with a quote and a backslash is escaped, and no entry carries a commit", async () => {
  await withShots("dir", async (dir) => {
    await demoShot(shooter(), { key: "k", description: 'say "hi" in C:\\dir' });
    const manifest = readFileSync(join(dir, "manifeste.toml"), "utf8");
    assert.match(manifest, /description = "say \\"hi\\" in C:\\\\dir"/);
    assert.doesNotMatch(manifest, /commit/);
  });
});

const filmer = (steps = []) => ({
  close: async () => { steps.push("close"); },
  video: () => ({ saveAs: async (path) => { steps.push("saveAs"); writeFileSync(path, "webm"); }, delete: async () => { steps.push("delete"); } }),
});

test("507:T3 demoRecording leaves the context options alone without E2E_SHOTS and adds recordVideo with it", async () => {
  const options = { viewport: { width: 800, height: 600 }, locale: "fr" };
  await withShots(undefined, async () => assert.deepEqual(demoRecording(options), options), { side: undefined });
  await withShots("dir", async () => {
    const got = demoRecording(options);
    assert.deepEqual({ ...got, recordVideo: undefined }, { ...options, recordVideo: undefined });
    assert.deepEqual(got.recordVideo.size, { width: 800, height: 600 });
    assert.ok(existsSync(got.recordVideo.dir));
    assert.equal(options.recordVideo, undefined, "the caller's options are not touched");
    rmSync(got.recordVideo.dir, { recursive: true, force: true });
  });
});

test("507:T3 demoClip writes nothing without E2E_SHOTS", async () => {
  await withShots(undefined, async (dir) => {
    const steps = [];
    await demoClip(filmer(steps), { key: "k", description: "d" });
    assert.deepEqual([readdirSync(dir), steps], [[], []]);
  }, { side: undefined });
});

test("507:T3 demoClip refuses an absent or false E2E_SIDE before it closes the page", async () => {
  for (const side of [undefined, "", "During"]) {
    await withShots("dir", async (dir) => {
      const steps = [];
      await assert.rejects(demoClip(filmer(steps), { key: "k", description: "d" }), /E2E_SIDE/);
      assert.deepEqual([readdirSync(dir), steps], [[], []]);
    }, { side });
  }
});

test("507:T3 demoClip closes the page, then saves the clip under its name, drops the raw one and writes the entry with E2E_REF", async () => {
  await withShots("dir", async (dir) => {
    const steps = [];
    await demoClip(filmer(steps), { key: "k", description: "d", expect: "e" });
    assert.deepEqual(steps, ["close", "saveAs", "delete"]);
    assert.deepEqual(readdirSync(dir).sort(), ["k-before.webm", "manifeste.toml"]);
    assert.match(readFileSync(join(dir, "manifeste.toml"), "utf8"), /\[\[shots\]\]\nfile = "k-before\.webm"\nkey = "k"\nside = "before"\nref = "abc1234"\ndescription = "d"\nexpect = "e"\n/);
  }, { side: "before", ref: "abc1234" });
  await withShots("dir", async (dir) => {
    await demoClip(filmer(), { key: "k", description: "d", config: "theme=dark" });
    assert.deepEqual(readdirSync(dir).sort(), ["k-after-theme=dark.webm", "manifeste.toml"]);
    assert.doesNotMatch(readFileSync(join(dir, "manifeste.toml"), "utf8"), /ref/);
  });
});
