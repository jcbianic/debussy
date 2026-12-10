// End to end, a build that an extension's layer breaks (card 446, C3): `debussy start` serves the console all the same, without any layer, the extension at fault is
// `failed` in /extensions with its cause, and the Extensions link of the sidebar's foot carries a warning badge. The broken layer is written here, in a throwaway folder
// (never in the repository: a broken file would fail its lint and typecheck). Prerequisites as `sessions.e2e.test.mjs`. Run: `pnpm e2e` (`E2E_KEEP=1` keeps the folders).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { cleanEnv, e2ePorts, onKilled } from "./env.mjs";

const EACH = { timeout: 120_000 };
const here = dirname(fileURLToPath(import.meta.url));
const core = join(here, "..", "..");
const { gateway: GATEWAY, console: CONSOLE } = await e2ePorts("E2E_EXTBUILD");
const BASE = `http://127.0.0.1:${CONSOLE}`;
const LOGIN = "jc", PASSWORD = "un mot de passe";

const procs = [];
let root, env, browser, page, cookie;
const json = { "content-type": "application/json" };
const gateway = (path) => fetch(`http://127.0.0.1:${GATEWAY}${path}`, { headers: { cookie } });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function until(what, ask, { tries = 600, pause = 200 } = {}) {
  for (let i = 0; i < tries; i++) { if (await ask()) return; await sleep(pause); }
  throw new Error(`${what}: never`);
}

/** An extension « broken »: a package, found by PYTHONPATH, whose console layer has a page that Vue cannot compile. */
function brokenExtension(folder) {
  const pkg = join(folder, "debussy_broken");
  mkdirSync(join(pkg, "console", "app", "pages"), { recursive: true });
  mkdirSync(join(folder, "debussy_broken-0.0.0.dist-info"));
  writeFileSync(join(pkg, "__init__.py"), "def wire(debussy):\n    pass\n");
  writeFileSync(join(pkg, "console", "nuxt.config.ts"), "export default {};\n");
  writeFileSync(join(pkg, "console", "app", "pages", "broken.vue"), "<template><div></template>\n");   // an unclosed element
  writeFileSync(join(folder, "debussy_broken-0.0.0.dist-info", "METADATA"), "Metadata-Version: 2.1\nName: debussy-broken\nVersion: 0.0.0\n");
  writeFileSync(join(folder, "debussy_broken-0.0.0.dist-info", "entry_points.txt"), "[debussy.extensions]\nbroken = debussy_broken:wire\n\n[debussy.console]\nbroken = debussy_broken\n");
}

before(async () => {
  root = mkdtempSync(join(tmpdir(), "debussy-e2e-extbuild-"));
  const instance = join(root, "instance"), packages = join(root, "packages");
  mkdirSync(instance);
  mkdirSync(packages);
  brokenExtension(packages);
  writeFileSync(join(instance, "debussy.toml"), '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.3.0"\n\n[extensions.probe]\n\n[extensions.broken]\n');
  env = {
    ...cleanEnv(process.env), TZ: "UTC", DEBUSSY_RUNTIME: join(root, "runtime"), DEBUSSY_INSTANCE: instance, DEBUSSY_CLAUDE: join(here, "fake-claude.py"), DEBUSSY_GH: join(here, "fake-gh.py"),
    PYTHONPATH: [join(here, "probe"), packages, process.env.PYTHONPATH].filter(Boolean).join(delimiter),
  };
  const login = spawnSync("uv", ["run", "python", "-c", `from debussy.kernel.settings import Settings; Settings.from_env().directors.found('${LOGIN}', '${LOGIN}', '${PASSWORD}')`], { cwd: core, env, encoding: "utf8" });
  assert.equal(login.status, 0, login.stderr);
  procs.push(spawn("uv", ["run", "debussy", "start", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env, stdio: "inherit" }));
  await until("the gateway", () => fetch(`http://127.0.0.1:${GATEWAY}/health`).then((r) => r.ok, () => false));
  await until("the console", () => fetch(BASE).then((r) => r.ok, () => false));   // it answers: the build held
  const given = await fetch(`http://127.0.0.1:${GATEWAY}/director`, { method: "POST", headers: json, body: JSON.stringify({ login: LOGIN, password: PASSWORD }) });
  cookie = given.headers.getSetCookie()[0].split(";")[0];
  browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  const [name, ...value] = cookie.split("=");
  await context.addCookies([{ name, value: value.join("="), url: BASE, httpOnly: true }]);
  page = await context.newPage();
}, { timeout: 900_000 });   // the first `debussy start` builds the console, twice

let tidying;
const teardown = () => (tidying ??= (async () => {
  await browser?.close();
  for (const p of procs) if (p.exitCode === null) p.kill("SIGINT");
  if (env) spawnSync("uv", ["run", "debussy", "stop"], { cwd: core, env, timeout: 3000, stdio: "ignore" });
  await sleep(procs.every((p) => p.exitCode !== null) ? 0 : 3000);
  if (process.env.E2E_KEEP) console.log(`kept: ${root}`);
  else if (root) rmSync(root, { recursive: true, force: true });
})());
onKilled(teardown);
after(teardown);

test("446:C3 a layer that breaks the build leaves the console up without layers: the extension is failed with its cause, and the Extensions link warns", EACH, async () => {
  const record = JSON.parse(readFileSync(join(root, "runtime", "extensions", ".console.json"), "utf8"));
  assert.deepEqual(Object.keys(record.failed), ["broken"]);
  const listed = await (await gateway("/instance/extensions")).json();
  const broken = listed.find((e) => e.name === "broken");
  assert.equal(broken.state, "failed");
  assert.match(broken.why, /sans aucune couche d'extension/);
  assert.equal(listed.find((e) => e.name === "probe").state, "loaded");
  await page.goto(`${BASE}/extensions`);
  await page.locator("[data-test=extension-broken-state]").waitFor();
  assert.match(await page.locator("[data-test=extension-broken-state]").innerText(), /en faute|échou/i);
  assert.equal((await page.locator("[data-test=nav-extensions-badge]").first().innerText()).trim().startsWith("1"), true);
  assert.equal(existsSync(join(root, "runtime", "logs", "build.log")), true, "the journal of the failed build is kept");
});
