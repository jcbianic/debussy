// A throwaway instance of Debussy: the console and the gateway of a core's code on an instance of their own in $TMPDIR, with the fake `claude`, `gh` and `vibe` of the e2e. It seeds nothing. Two callers: `scripts/preview.mjs` and the demo walks (`e2e/demo/*.demo.mjs`).
// `debussy start` puts the gateway and the console in process groups of their own: killing the caller's group does not reach them, `debussy stop` does.
import { spawn, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { cleanEnv, freePort } from "./env.mjs";

const here = dirname(fileURLToPath(import.meta.url));
export const OWN_CORE = resolve(here, "..", "..");
/** The Director's login on the throwaway instance; the domain wants 8 characters at least in a password. */
export const LOGIN = "apercu";
export const PASSWORD = "apercu-apercu";

export function instanceToml() {
  return '[instance]\nid = "apercu"\nname = "Aperçu"\nversion = "0.0.0"\n';
}

export function instanceEnv(shell, root, e2e) {
  return {
    ...cleanEnv(shell), DEBUSSY_INSTANCE: join(root, "instance"), DEBUSSY_RUNTIME: join(root, "runtime"),
    DEBUSSY_CLAUDE: join(e2e, "fake-claude.py"), DEBUSSY_GH: join(e2e, "fake-gh.py"), DEBUSSY_VIBE: join(e2e, "fake-vibe.py"),
    DEBUSSY_MISTRAL_API: "http://127.0.0.1:9/v1",   // nothing answers there: the console's `look` of the Mistral allowance never reaches Mistral (ADR 0020 D12)
  };
}

export function debussyCommand(core = OWN_CORE, args = []) {
  return { command: "uv", args: ["run", "debussy", ...args], cwd: core };
}

const until = async (url, what) => {
  for (let i = 0; i < 1500; i++) {   // the first time, `debussy start` builds the console
    try { if ((await fetch(url)).ok) return; } catch { /* not yet */ }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`${what} does not answer (${url})`);
};

/** Resolves once the instance answers: `{ url, gatewayUrl, instance, key(), exited, debussy(...args), adopt(kind, ...ids), invite(login, name), signIn(context), stop() }`. `founded: false` leaves the hub with no login, for the console's door to found (`signIn` then has no login to give). */
export async function throwaway({ core = OWN_CORE, consolePort, founded = true } = {}) {
  const root = mkdtempSync(join(tmpdir(), "debussy-apercu-"));
  mkdirSync(join(root, "instance"));
  writeFileSync(join(root, "instance", "debussy.toml"), instanceToml());
  const env = instanceEnv(process.env, root, here);
  const run = (args, options = {}) => {
    const { command, args: argv, cwd } = debussyCommand(core, args);
    return spawnSync(command, argv, { cwd, env, encoding: "utf8", ...options });
  };
  const python = (code, ...argv) => spawnSync("uv", ["run", "python", "-c", code, ...argv], { cwd: core, env, encoding: "utf8" });
  let start, stopping;
  const stop = () => (stopping ??= (async () => {
    if (start && start.exitCode === null) {
      const exited = new Promise((done) => start.once("exit", done));
      start.kill("SIGINT");   // Ctrl-C: `start` stops what it started, within the supervisor's grace of 5 s (ADR 0097, D3)
      await Promise.race([exited, new Promise((done) => setTimeout(done, 6000))]);
    }
    run(["stop"], { timeout: 4000, stdio: "ignore" });
    rmSync(root, { recursive: true, force: true });
  })());
  try {
    // On a hub that listens off nothing, `debussy start` asks no login: the console's door founds the first. Founded here, through the domain, unless the caller leaves that to the door.
    if (founded) {
      const login = python(`from debussy.kernel.settings import Settings; Settings.from_env().directors.found('${LOGIN}', '${LOGIN}', '${PASSWORD}')`);
      if (login.status !== 0) throw new Error(login.stderr);
    }
    const gateway = await freePort();
    const port = consolePort ?? await freePort();
    const { command, args, cwd } = debussyCommand(core, ["start", "--gateway-port", String(gateway), "--console-port", String(port)]);
    start = spawn(command, args, { cwd, env, stdio: "inherit" });
    await until(`http://127.0.0.1:${gateway}/health`, "the gateway");
    await until(`http://127.0.0.1:${port}`, "the console");
    const url = `http://127.0.0.1:${port}`;
    return {
      url, gatewayUrl: `http://127.0.0.1:${gateway}`, instance: join(root, "instance"), key: () => readFileSync(join(root, "runtime", "director.key"), "utf8").trim(),
      exited: new Promise((done) => start.once("exit", (status) => done(status ?? 1))),
      debussy: (...args) => run(args),
      // A board's file written by hand is read at an id of the emitted form that the registry knows (ADR 0076): this inscribes `ids` as a fixture would.
      adopt: (kind, ...ids) => python("import sys; from debussy.ids import Ids; from debussy.kernel.settings import Settings; from debussy.schema import open_ledger; "
        + "Ids(open_ledger(Settings.from_env().ledger)).adopt(sys.argv[2:], sys.argv[1])", kind, ...ids),
      // `debussy director invite` needs the hub's terminal: the same verb, through the domain. It gives the secret of the link.
      invite(login, name) {
        const invited = python("import sys; from debussy.kernel.settings import Settings; print(Settings.from_env().directors.invite(*sys.argv[1:]))", login, name);
        if (invited.status !== 0) throw new Error(invited.stderr);
        return invited.stdout.trim();
      },
      async signIn(context) {
        const given = await fetch(`http://127.0.0.1:${gateway}/director`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ login: LOGIN, password: PASSWORD }) });
        if (!given.ok) throw new Error(`the door refused the Director's login: ${given.status} ${await given.text()}`);
        const [name, ...value] = given.headers.getSetCookie()[0].split(";")[0].split("=");
        await context.addCookies([{ name, value: value.join("="), url, httpOnly: true }]);
      },
      stop,
    };
  } catch (e) {
    await stop();
    throw e;
  }
}
