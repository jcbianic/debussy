// A throwaway Debussy like e2e/instance.mjs `throwaway()`, in $TMPDIR, with the e2e's fake agents and fake gh, the identity tourner.mjs is given and a Director whose login may be shown; removed when the shoot ends.
// Safety: the agents' launcher reads DEBUSSY_GATEWAY_PORT (3151 by default: a real instance's gateway on the shooting machine), not the `--gateway-port` given to `debussy start`. Both are set to a free port, and the PATH loses the launchers of running instances (`debussy-<uid>-<port>`), so that no fake agent can reach a real gateway.
import { spawn, spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, openSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { AGENTS, STEWARD } from "./donnees.mjs";

const here = dirname(fileURLToPath(import.meta.url));
/** Ports this shoot never takes: the real instances' on the shooting machine (their `debussy.toml` [ports]), 3150/3151 the defaults. */
const TAKEN = new Set([3150, 3151, 3160, 3161, 3350, 3351, 3450, 3451]);
export const DIRECTOR = { login: "jcbianic", name: "jcbianic", password: "demo-video-shoot" };

export const idOf = (name) => name.normalize("NFD").replace(/[^A-Za-z0-9]/g, "").toLowerCase() || "demo";

export async function startInstance({ product, work, name, icon, avatars, log }) {
  const core = join(product, "core");
  const { instanceEnv } = await import(join(core, "console/e2e/instance.mjs"));
  const { freePort } = await import(join(core, "console/e2e/env.mjs"));
  const root = mkdtempSync(join(tmpdir(), "debussy-video-"));
  const inst = join(root, "instance");
  for (const d of ["", "agents", "avatars", "boards"]) mkdirSync(join(inst, d), { recursive: true });
  copyFileSync(icon, join(inst, "icon.png"));
  writeFileSync(join(inst, "debussy.toml"),
    `[instance]\nid = "${idOf(name)}"\nname = "${name}"\nversion = "0.1.0"\nproduct = "jcbianic/debussy"\nsteward = "${STEWARD}"\nicon = "icon.png"\n`);
  // Connectors the fake agent says it was given (github, gmail), defined and named so that the home page reports none undeclared nor agents still on the account's (ADR 0098). The command is never run.
  writeFileSync(join(inst, "mcp.toml"), '[github]\ncommand = "true"\nargs = []\n\n[gmail]\ncommand = "true"\nargs = []\n');
  for (const [id, [name, face]] of Object.entries(AGENTS)) {
    const from = join(avatars, `${face}.png`);
    if (!existsSync(from)) throw new Error(`no face ${from}`);
    copyFileSync(from, join(inst, "avatars", `${face}.png`));
    writeFileSync(join(inst, "agents", `${id}.toml`), `department = "Demo"\nmcp = ["github", "gmail"]\n[persona]\nname = "${name}"\nface = "avatars/${face}.png"\n`);
  }

  // The product's fakes, and the shoot's wrapper of its fake agent (it plays the queued acts). The agents' commands are words this repository keeps out of its text (build.py stores them reversed): spelled the same way here.
  const [agent, other] = ["edualc", "ebiv"].map((w) => [...w].reverse().join(""));
  const fake = join(work, "fake");
  rmSync(fake, { recursive: true, force: true });
  mkdirSync(fake, { recursive: true });
  copyFileSync(join(here, "..", "faux-agent.py"), join(fake, `fake-${agent}.py`));
  writeFileSync(join(fake, "orig.txt"), join(core, "console/e2e", `fake-${agent}.py`));
  for (const f of ["fake-gh.py", `fake-${other}.py`, "fake-mistral.py"]) symlinkSync(join(core, "console/e2e", f), join(fake, f));

  const port = async () => { for (;;) { const p = await freePort(); if (!TAKEN.has(p)) return p; } };
  const gateway = await port(), consolePort = await port();
  const path = process.env.PATH.split(":").filter((d) => !/debussy-\d+-\d+/.test(d)).join(":");
  if (TAKEN.has(gateway) || TAKEN.has(consolePort)) throw new Error(`port ${gateway}/${consolePort}: a real instance's`);
  writeFileSync(join(fake, "port.txt"), String(gateway));   // the fake agent checks its launcher is this gateway's (faux-agent.py)
  const env = { ...instanceEnv({ ...process.env, PATH: path }, root, fake), DEBUSSY_GATEWAY_PORT: String(gateway), DEBUSSY_CONSOLE_PORT: String(consolePort) };
  const run = (args) => spawnSync("uv", ["run", "debussy", ...args], { cwd: core, env, encoding: "utf8" });
  const python = (code, ...argv) => spawnSync("uv", ["run", "python", "-c", code, ...argv], { cwd: core, env, encoding: "utf8" });
  const found = python("import sys; from debussy.kernel.settings import Settings; Settings.from_env().directors.found(*sys.argv[1:])",
    DIRECTOR.login, DIRECTOR.name, DIRECTOR.password);
  if (found.status !== 0) throw new Error(found.stderr);

  const out = openSync(log, "a");
  const start = spawn("uv", ["run", "debussy", "start", "--gateway-port", String(gateway), "--console-port", String(consolePort)],
    { cwd: core, env, stdio: ["ignore", out, out] });
  let stopping;
  const stop = () => (stopping ??= (async () => {
    if (start.exitCode === null) {
      const exited = new Promise((done) => start.once("exit", done));
      start.kill("SIGINT");
      await Promise.race([exited, new Promise((done) => setTimeout(done, 6000))]);
    }
    spawnSync("uv", ["run", "debussy", "stop"], { cwd: core, env, timeout: 6000, stdio: "ignore" });
    // The runs of the fake agent outlive the services (the instance session's `RUN sleep 3600`): every process started from this shoot's fakes, and what they started, is ended.
    const ps = spawnSync("ps", ["-eo", "pid=,ppid=,command="], { encoding: "utf8" }).stdout.split("\n")
      .map((l) => l.trim().match(/^(\d+)\s+(\d+)\s+(.*)$/)).filter(Boolean).map(([, pid, ppid, cmd]) => ({ pid: +pid, ppid: +ppid, cmd }));
    const doomed = new Set(ps.filter((p) => p.cmd.includes(fake) && p.pid !== process.pid).map((p) => p.pid));
    for (let grew = true; grew;) { grew = false; for (const p of ps) if (doomed.has(p.ppid) && !doomed.has(p.pid)) { doomed.add(p.pid); grew = true; } }
    for (const pid of doomed) { try { process.kill(pid, "SIGTERM"); } catch { /* gone */ } }
    rmSync(root, { recursive: true, force: true });
  })());
  const until = async (url) => {
    for (let i = 0; i < 4500; i++) {   // the first `debussy start` of a checkout builds the console: minutes
      if (start.exitCode !== null) throw new Error(`debussy start ended (${start.exitCode}), see ${log}`);
      try { if ((await fetch(url)).ok) return; } catch { /* not yet */ }
      await new Promise((r) => setTimeout(r, 200));
    }
    throw new Error(`${url} does not answer`);
  };
  try {
    await until(`http://127.0.0.1:${gateway}/health`);
    await until(`http://127.0.0.1:${consolePort}`);
  } catch (e) { await stop(); throw e; }

  const url = `http://127.0.0.1:${consolePort}`;
  return {
    url, id: idOf(name), instance: inst, fake, stop, gateway: `http://127.0.0.1:${gateway}`, env, core,
    debussy(...args) {
      const r = run(args);
      if (r.status !== 0) throw new Error(`debussy ${args.join(" ")}\n${r.stdout}\n${r.stderr}`);
      return r.stdout;
    },
    adopt(kind, ...ids) {
      const r = python("import sys; from debussy.ids import Ids; from debussy.kernel.settings import Settings; from debussy.schema import open_ledger; "
        + "Ids(open_ledger(Settings.from_env().ledger)).adopt(sys.argv[2:], sys.argv[1])", kind, ...ids);
      if (r.status !== 0) throw new Error(r.stderr);
    },
    queue(card, acts) { writeFileSync(join(fake, "queue.json"), JSON.stringify({ card: String(card), acts })); },
    queued() { return existsSync(join(fake, "queue.json")) || existsSync(join(fake, "queue.running")); },
    /** A session as the console's Instance page starts it (POST /instance/sessions): a new instance says on the home page it has none. Its agent (the fake) keeps working while the shoot lasts (its line `RUN`), so it waits for no one. */
    async instanceSession(text) {
      const given = await fetch(`http://127.0.0.1:${gateway}/director`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ login: DIRECTOR.login, password: DIRECTOR.password }) });
      const cookie = given.headers.getSetCookie()[0].split(";")[0];
      const r = await fetch(`http://127.0.0.1:${gateway}/instance/sessions`, { method: "POST", headers: { "content-type": "application/json", cookie }, body: JSON.stringify({ text: `${text}\nRUN sleep 3600` }) });
      if (!r.ok) throw new Error(`instance session: ${r.status} ${await r.text()}`);
    },
    async signIn(context) {
      const given = await fetch(`http://127.0.0.1:${gateway}/director`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ login: DIRECTOR.login, password: DIRECTOR.password }) });
      if (!given.ok) throw new Error(`login refused: ${given.status} ${await given.text()}`);
      const [name, ...value] = given.headers.getSetCookie()[0].split(";")[0].split("=");
      await context.addCookies([{ name, value: value.join("="), url, httpOnly: true }]);
    },
  };
}
