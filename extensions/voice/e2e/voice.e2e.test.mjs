// End to end, Voice's dictation (ADR 0058): `debussy start` with the extension declared, its console layer built in, a real Chromium whose
// microphone is a file (the browser's fake device), and faster-whisper replaced by a stand-in (e2e/stubs: the real engine is tried by hand).
// Prerequisites: `uv sync` in core/ and `pnpm install` in core/console. Run with the console's e2e: `pnpm e2e` there (one file at a time:
// the console is built for the layers each instance turns on). `E2E_KEEP=1` keeps the folders.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn, spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const core = join(here, "..", "..", "..", "core");
const consoleDir = join(core, "console");
const { chromium } = createRequire(join(consoleDir, "package.json"))("playwright");
const { cleanEnv, e2ePorts, metaKey } = await import(join(consoleDir, "e2e", "env.mjs"));
const { gateway: GATEWAY, console: CONSOLE } = await e2ePorts("E2E_VOICE");
const BASE = `http://127.0.0.1:${CONSOLE}`;

let tmp, instance, env, browser, context, page, key, log, posts;
const procs = [];

/** Three seconds of a tone as a WAV file, what the browser's fake microphone plays over and over. */
function tone() {
  const samples = new Int16Array(16000 * 3).map((_, i) => Math.round(Math.sin((i * 2 * Math.PI * 440) / 16000) * 8000));
  const head = Buffer.alloc(44);
  head.write("RIFF", 0); head.writeUInt32LE(36 + samples.length * 2, 4); head.write("WAVEfmt ", 8); head.writeUInt32LE(16, 16);
  head.writeUInt16LE(1, 20); head.writeUInt16LE(1, 22); head.writeUInt32LE(16000, 24); head.writeUInt32LE(32000, 28);
  head.writeUInt16LE(2, 32); head.writeUInt16LE(16, 34); head.write("data", 36); head.writeUInt32LE(samples.length * 2, 40);
  return Buffer.concat([head, Buffer.from(samples.buffer)]);
}

async function until(url, what) {
  for (let i = 0; i < 900; i++) {   // the first time, `debussy start` builds the console
    try { if ((await fetch(url)).ok) return; } catch { /* not yet */ }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`${what} does not answer (${url})`);
}

/** What the page counts of the microphone: how often it was asked for, and how many of its tracks are still live. */
const mic = () => page.evaluate(() => window.__mic);
const live = (n) => page.waitForFunction((n) => window.__mic.live === n, n);
const hydrated = () => page.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);

before(async () => {
  tmp = mkdtempSync(join(tmpdir(), "debussy-e2e-voice-"));
  instance = join(tmp, "instance");
  const model = join(tmp, "model");
  mkdirSync(instance); mkdirSync(model);
  writeFileSync(join(model, "model.bin"), "x");   // a model folder the instance already has: nothing is fetched
  writeFileSync(join(tmp, "tone.wav"), tone());
  log = join(tmp, "samples.log");
  writeFileSync(join(instance, "debussy.toml"),
    `[instance]\nid = "voix"\nname = "Voix"\nversion = "0.1.0"\n\n[extensions.voice]\npath = "${model}"\nlanguage = "fr"\n\n[shortcuts]\n"voice.dictate" = "meta+shift+y"\n`);
  const voice = join(here, "..");
  env = {
    ...cleanEnv(process.env), DEBUSSY_RUNTIME: join(tmp, "runtime"), DEBUSSY_CLAUDE: join(consoleDir, "e2e", "fake-claude.py"), DEBUSSY_INSTANCE: instance,
    // the extension is « installed » by the path (its dist-info is beside), faster-whisper and numpy are the stand-ins
    PYTHONPATH: [join(here, "stubs"), voice, join(here, "installed"), process.env.PYTHONPATH].filter(Boolean).join(delimiter), STUB_LOG: log,
  };
  // `debussy start` refuses without the Director's login (typed on a terminal): here, the same credentials set through the domain
  const login = spawnSync("uv", ["run", "python", "-c", "from debussy.kernel.settings import Settings; Settings.from_env().director.set_login('jc', 'un mot de passe')"], { cwd: core, env, encoding: "utf8" });
  assert.equal(login.status, 0, login.stderr);
  procs.push(spawn("uv", ["run", "debussy", "start", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env, stdio: "inherit" }));
  await until(`http://127.0.0.1:${GATEWAY}/health`, "the gateway");
  await until(BASE, "the console");
  key = readFileSync(join(tmp, "runtime", "director.key"), "utf8").trim();
  browser = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", `--use-file-for-fake-audio-capture=${join(tmp, "tone.wav")}`] });
  context = await browser.newContext({ viewport: { width: 1200, height: 800 } });
  page = await context.newPage();
  posts = 0;
  page.on("request", (r) => { if (r.method() === "POST" && r.url().endsWith("/api/voice/transcriptions")) posts++; });
  await page.addInitScript(() => {   // counts the microphone: opened by a gesture only, its tracks stopped as the dictation ends
    window.__mic = { opened: 0, live: 0 };
    const ask = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async (constraints) => {
      window.__mic.opened++;
      const stream = await ask(constraints);
      for (const track of stream.getTracks()) {
        window.__mic.live++;
        const stop = track.stop.bind(track);
        track.stop = () => { if (track.readyState === "live") window.__mic.live--; stop(); };
      }
      return stream;
    };
  });
  await page.goto(`${BASE}/login`);
  await hydrated();
  await page.fill("[data-test=director-name]", "jc");
  await page.fill("[data-test=director-password]", "un mot de passe");
  await page.click("[data-test=director-give]");
  await page.waitForURL(`${BASE}/`);   // the home, a placeholder: the sessions are a tab of Observabilité
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
});

after(async () => {
  await browser?.close();
  for (const p of procs) if (p.exitCode === null) p.kill("SIGINT");
  await new Promise((r) => setTimeout(r, 1500));
  if (process.env.E2E_KEEP) console.log(`kept: ${tmp}`); else if (tmp) rmSync(tmp, { recursive: true, force: true });
});

const mark = () => page.locator("[data-test=voice-mic]");
const note = () => page.locator("[data-test=voice-note]");

test("the route is behind the door and says the engine is ready; the limits come from the gateway", async () => {
  const cookie = (await context.cookies()).map((c) => `${c.name}=${c.value}`).join("; ");
  assert.equal((await fetch(`http://127.0.0.1:${GATEWAY}/voice/status`)).status, 401);
  const status = await (await fetch(`http://127.0.0.1:${GATEWAY}/voice/status`, { headers: { cookie } })).json();
  assert.equal(status.state, "ready");
  assert.ok((await (await fetch(`http://127.0.0.1:${GATEWAY}/limits`, { headers: { cookie } })).json()).extensions.voice.audio_seconds > 0);
});

test("the microphone is opened by a gesture alone: a field takes a button, and nothing is recorded before it is pressed", async () => {
  await page.click("[data-test=new-session]");
  await page.locator("textarea").first().focus();   // a UTextarea of the session layer
  await mark().waitFor();
  assert.deepEqual(await mic(), { opened: 0, live: 0 });
});

test("dictating in a UTextarea: the text is in the field, the bound value follows, the form is not sent, the microphone is closed", async () => {
  const field = page.locator("textarea").first();
  await field.fill("Salut");
  await field.focus();
  await mark().click();   // the pointer down does not take the focus from the field
  await live(1);
  await page.locator("[data-test=voice][data-state=listening]").waitFor();
  assert.match(await note().innerText(), /J'écoute/);
  await page.waitForTimeout(1200);   // the fake microphone plays the tone meanwhile
  await mark().click();
  await page.waitForFunction(() => document.querySelector("textarea").value.includes("bonjour"));
  assert.equal(await field.inputValue(), "Salut bonjour à tous");
  await live(0);
  assert.equal(posts, 1);
  assert.match(page.url(), /\/observability\/sessions$/);   // nothing was validated
  assert.equal(await page.locator("button[type=submit]:has-text('Démarrer')").isDisabled(), false);   // the field counts as typed (v-model followed)
  await field.press("End");
  await page.keyboard.type("!");
  assert.equal(await field.inputValue(), "Salut bonjour à tous!");
  assert.ok(readFileSync(log, "utf8").split("\n").filter(Boolean).every((n) => Number(n) > 16000), "the engine got the browser's recording as 16 kHz samples");
});

test("the focus lost drops the recording: the microphone goes out and nothing is sent", async () => {
  await page.locator("textarea").first().focus();
  await mark().click();
  await live(1);
  await page.locator("textarea").first().evaluate((el) => el.blur());   // the focus leaves the field (a dialog is open: nothing else to click)
  await live(0);
  await mark().waitFor({ state: "detached" });
  assert.equal(posts, 1);
});

test("a page change drops it too", async () => {
  await page.locator("textarea").first().focus();
  await mark().click();
  await live(1);
  await page.keyboard.press("Escape");
  await page.goto(`${BASE}/instance/shortcuts`);   // a full load here: the microphone of the old page is gone with it, so the router's change is tried below
  await hydrated();
  await page.locator("[data-test=shortcuts-ask]").focus();   // a UTextarea of the instance layer
  await mark().click();
  await live(1);
  await page.locator("#rail a[href='/observability']").first().click();   // the router changes the page, the field is gone
  await page.waitForURL(/\/observability(\/sessions)?$/);
  await live(0);
  assert.equal(posts, 1);
});

test("dictating in a UInput of another layer, with the command the instance gave a chord to", async () => {
  await page.goto(`${BASE}/instance/shortcuts`);
  await hydrated();
  assert.match(await page.locator("[data-test=\"shortcut-voice.dictate\"]").innerText(), /Dicter dans le champ actif/);   // the page lists it
  const field = page.locator("[data-test=\"shortcut-field-go.sessions\"]");
  await field.fill("");
  await field.focus();
  await mark().waitFor();
  await page.keyboard.press(`${metaKey()}+Shift+Y`);   // the chord acts while a field is typed in
  await live(1);
  await page.waitForTimeout(1200);
  await page.keyboard.press(`${metaKey()}+Shift+Y`);
  await page.waitForFunction(() => document.querySelector("[data-test=\"shortcut-field-go.sessions\"]").value.includes("bonjour"));
  assert.equal(await field.inputValue(), "bonjour à tous");
  await live(0);
  assert.equal(posts, 2);
});

test("a field that takes no dictation has no microphone: a password, and a field marked data-no-dictate", async () => {
  await page.evaluate(() => {
    document.body.insertAdjacentHTML("beforeend", "<input id=secret type=password><div data-no-dictate><input id=marked type=text></div><input id=plain type=text>");
  });
  for (const id of ["secret", "marked"]) {
    await page.locator(`#${id}`).focus();
    await page.waitForTimeout(150);
    assert.equal(await page.locator("[data-test=voice]").count(), 0, id);
  }
  await page.locator("#plain").focus();
  await mark().waitFor();
});

test("what is missing is said in French: no engine has no microphone; no model offers its download, which only asks the queue", async () => {
  const answer = (state) => page.route("**/api/voice/status", (route) => route.fulfill({ json: { state, language: "fr", model: "small" } }));
  await answer("no-engine");
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.click("[data-test=new-session]");
  await page.locator("textarea").first().focus();
  await note().waitFor();
  assert.match(await note().innerText(), /moteur de reconnaissance n'est pas installé/);
  assert.equal(await mark().count(), 0);
  await page.unroute("**/api/voice/status");
  await answer("no-model");
  await page.route("**/api/voice/model", (route) => route.fulfill({ json: { job: 3, model: "small" } }));
  await page.goto(`${BASE}/observability/sessions`);
  await hydrated();
  await page.click("[data-test=new-session]");
  await page.locator("textarea").first().focus();
  await page.locator("[data-test=voice-download]").click();
  await page.getByText("Téléchargement du modèle lancé").waitFor();
  assert.deepEqual(await mic(), { opened: 0, live: 0 });
  await page.unroute("**/api/voice/status");
  await page.unroute("**/api/voice/model");
});

test("a browser that can neither record nor recognise speech offers no microphone and reads no status", async () => {
  const bare = await context.newPage();
  const asked = [];
  bare.on("request", (r) => r.url().includes("/api/voice/") && asked.push(r.url()));
  await bare.addInitScript(() => { delete window.MediaRecorder; delete window.SpeechRecognition; delete window.webkitSpeechRecognition; });
  await bare.goto(`${BASE}/observability/sessions`);
  await bare.waitForFunction(() => window.useNuxtApp?.().isHydrating === false);
  await bare.click("[data-test=new-session]");
  await bare.locator("textarea").first().focus();
  await bare.waitForTimeout(300);
  assert.equal(await bare.locator("[data-test=voice]").count(), 0);
  assert.deepEqual(asked, []);
  await bare.close();
});
