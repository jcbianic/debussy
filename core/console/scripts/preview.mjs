// `node scripts/preview.mjs --console-port <port>`: the console of this branch, on a throwaway instance (the recipe `apercu` of a board's card).
// It makes an instance of its own in $TMPDIR (a `debussy.toml`, a runtime, the Director's login `apercu`), starts `debussy start` on the branch's code
// with the fake `claude`, `gh` and `vibe` of the e2e, and removes all of it when it is killed. It seeds nothing: the instance is empty.
// `debussy start` puts the gateway and the console in process groups of their own: killing this script's group does not reach them, `debussy stop` does.
import { spawn, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { cleanEnv, freePort, onKilled } from "../e2e/env.mjs";

const USAGE = "usage: node scripts/preview.mjs --console-port <port>";
/** The Director's login on the throwaway instance; the domain wants 8 characters at least in a password. */
export const PREVIEW_LOGIN = "apercu";
export const PREVIEW_PASSWORD = "apercu-apercu";

/** The console's port, from `--console-port <port>`. */
export function previewPort(argv) {
  const at = argv.indexOf("--console-port");
  const port = at < 0 ? NaN : Number(argv[at + 1]);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error(USAGE);
  return port;
}

/** The instance's definition: the least `debussy start` reads. */
export function previewToml() {
  return '[instance]\nid = "apercu"\nname = "Aperçu"\nversion = "0.0.0"\n';
}

/** The environment of `debussy start` and `debussy stop`: the shell's less `DEBUSSY_*`, then the instance, its runtime and the fakes. */
export function previewEnv(shell, root, e2e) {
  return {
    ...cleanEnv(shell), DEBUSSY_INSTANCE: join(root, "instance"), DEBUSSY_RUNTIME: join(root, "runtime"),
    DEBUSSY_CLAUDE: join(e2e, "fake-claude.py"), DEBUSSY_GH: join(e2e, "fake-gh.py"), DEBUSSY_VIBE: join(e2e, "fake-vibe.py"),
  };
}

async function main() {
  const port = previewPort(process.argv.slice(2));
  const here = dirname(fileURLToPath(import.meta.url));
  const core = join(here, "..", "..");
  const root = mkdtempSync(join(tmpdir(), "debussy-apercu-"));
  mkdirSync(join(root, "instance"));
  writeFileSync(join(root, "instance", "debussy.toml"), previewToml());
  const env = previewEnv(process.env, root, join(here, "..", "e2e"));
  const tidy = () => rmSync(root, { recursive: true, force: true });
  let killed = false, started;
  const exited = new Promise((done) => (started = done));
  // Killed: `debussy stop` stops the services, and `debussy start`, which a signal to this group reached too, stops them on its own: the folder holds
  // their pid files and goes only once `start` has exited, within the supervisor's grace of 5 s (ADR 0097, D3), bounded here to 4 s.
  onKilled(async () => {
    killed = true;
    const stopped = new Promise((done) => spawn("uv", ["run", "debussy", "stop"], { cwd: core, env, stdio: "ignore" }).once("exit", done));
    const grace = new Promise((done) => setTimeout(done, 4000));
    await Promise.race([Promise.all([stopped, exited]), grace]);
    tidy();
  });
  // `debussy start` refuses without the Director's login (typed on a terminal): here, the same credentials set through the domain, as the e2e does.
  const login = spawnSync("uv", ["run", "python", "-c", `from debussy.kernel.settings import Settings; Settings.from_env().director.set_login('${PREVIEW_LOGIN}', '${PREVIEW_PASSWORD}')`], { cwd: core, env, encoding: "utf8" });
  if (login.status !== 0) { tidy(); throw new Error(login.stderr); }
  const gateway = await freePort();
  const start = spawn("uv", ["run", "debussy", "start", "--gateway-port", String(gateway), "--console-port", String(port)], { cwd: core, env, stdio: "inherit" });
  start.once("exit", (status) => {
    started();
    if (!killed) { tidy(); process.exit(status ?? 1); }
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((e) => { console.error(e.message); process.exit(2); });
}
