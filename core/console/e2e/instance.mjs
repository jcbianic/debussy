// A throwaway instance of Debussy: the console and the gateway of a core's code on an instance of their own in $TMPDIR, with the fake `claude`, `gh` and `vibe` of the e2e. It seeds nothing. Two callers: `scripts/preview.mjs` and the demo walks (`e2e/demo/*.demo.mjs`).
// `debussy start` puts the gateway and the console in process groups of their own: killing the caller's group does not reach them, `debussy stop` does.
import { spawn, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { createServer, request } from "node:http";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { cleanEnv, ended, freePort, putAway, up } from "./env.mjs";
import { warm } from "./warm.mjs";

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
  };
}

export function debussyCommand(core = OWN_CORE, args = []) {
  return { command: "uv", args: ["run", "debussy", ...args], cwd: core };
}

/** Resolves once the instance answers: `{ url, gatewayUrl, instance, key(), exited, debussy(...args), adopt(kind, ...ids), invite(login, name), signIn(context), stop() }`. `founded: false` leaves the hub with no login, for the console's door to found (`signIn` then has no login to give). */
export async function throwaway({ core = OWN_CORE, consolePort, founded = true } = {}) {
  const root = mkdtempSync(join(tmpdir(), "debussy-apercu-"));
  mkdirSync(join(root, "instance"));
  writeFileSync(join(root, "instance", "debussy.toml"), instanceToml());
  const env = instanceEnv(process.env, root, here);
  if (core !== OWN_CORE) delete env.DEBUSSY_QUEUE_HOLD_AT;   // an older version of Debussy refuses `never`, and would not start
  const run = (args, options = {}) => {
    const { command, args: argv, cwd } = debussyCommand(core, args);
    return spawnSync(command, argv, { cwd, env, encoding: "utf8", ...options });
  };
  const { debussy, python } = warm(core, env);
  let start, stopping;
  const stop = () => (stopping ??= (async () => {
    if (start && start.exitCode === null) {
      start.kill("SIGINT");   // Ctrl-C: `start` stops what it started, within the supervisor's grace of 5 s (ADR 0097, D3)
      await ended([start], 6000);
    }
    run(["stop"], { timeout: 4000, stdio: "ignore" });
    await putAway(root);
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
    await up(start, `http://127.0.0.1:${gateway}/health`, `http://127.0.0.1:${port}`);
    const url = `http://127.0.0.1:${port}`;
    return {
      url, gatewayUrl: `http://127.0.0.1:${gateway}`, instance: join(root, "instance"), key: () => readFileSync(join(root, "runtime", "director.key"), "utf8").trim(),
      exited: new Promise((done) => start.once("exit", (status) => done(status ?? 1))),
      debussy,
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

/** A proxy in front of a gateway: `asked`, each GET it is asked, in order (the gateway writes no access log); each answer to a path of `late` is held until what `held` gives then resolves; and `forced[path]` makes of the gateway's own answer to a read the one it gives, `(body) => body`: whoever reads, the console's server as the browser. */
export async function gatewayBehind(gatewayUrl, { late = [], held } = {}) {
  const asked = [], forced = {};
  const target = new URL(gatewayUrl);
  const server = createServer((req, res) => {
    const change = req.method === "GET" && forced[req.url.split("?")[0]];
    if (req.method === "GET") asked.push(req.url);
    const forward = () => {
      const out = request({ host: target.hostname, port: target.port, path: req.url, method: req.method, headers: req.headers }, async (r) => {
        if (!change || r.statusCode !== 200) { res.writeHead(r.statusCode, r.headers); return r.pipe(res); }
        const body = change(JSON.parse(Buffer.concat(await r.toArray()).toString()));
        for (const length of ["content-length", "transfer-encoding"]) delete r.headers[length];   // the gateway's answer's, not this one's
        res.writeHead(200, r.headers).end(JSON.stringify(body));
      });
      out.on("error", () => res.destroy());
      req.pipe(out);
    };
    if (late.some((p) => req.url.startsWith(p))) held().then(forward); else forward();
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  return { url: `http://127.0.0.1:${server.address().port}`, asked, forced, stop: () => { server.close(); server.closeAllConnections(); } };
}

/** A console of its own in front of `gatewayUrl`, the build `debussy start` made: `{ url, said, stop }`, `said` the errors its server wrote (its stderr). It has just started and answered no page: its first `/` is the cold start's (server/utils/warm.ts). Nothing checks its `Host` (no DEBUSSY_CONSOLE_HOSTS): it answers where it listens. */
export async function consoleOf(gatewayUrl, core = OWN_CORE) {
  const port = await freePort(), said = [];
  const child = spawn(process.execPath, [".output/server/index.mjs"], { cwd: join(core, "console"), env: { ...cleanEnv(process.env), PORT: String(port), HOST: "127.0.0.1", NUXT_CORE_URL: gatewayUrl, NITRO_SHUTDOWN_TIMEOUT: "1000" }, stdio: ["inherit", "inherit", "pipe"] });
  child.stderr.setEncoding("utf8").on("data", (text) => { said.push(text); process.stderr.write(text); });
  const url = `http://127.0.0.1:${port}`;
  await up(child, `${url}/debussy.svg`);
  return { url, said, stop: () => { child.kill("SIGKILL"); } };
}

/** The page the console draws itself at `url`, once it is `whole`: it waits for some of its reads a moment only (`app/utils/soon.ts`), which a machine that stalls passes. After half a minute at least, the last it drew. */
export async function drawsWhole(url, cookie, whole) {
  for (let i = 0; ; i++) {
    const html = await (await fetch(url, { headers: { cookie, connection: "close" } })).text();
    if (whole(html) || i === 300) return html;
    await new Promise((r) => setTimeout(r, 100));
  }
}

/** The Home the console at `url` draws itself, once it does: it leaves it to the browser until it is warm, and each time the gateway takes a second to say it is there. */
export async function drawsHome(url, cookie) {
  const isHome = (html) => html.includes('data-test="home-band"'), html = await drawsWhole(url, cookie, isHome);
  if (!isHome(html)) throw new Error(`the console at ${url} never drew the Home`);
  return html;
}
