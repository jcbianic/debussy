// PROTOTYPE (throwaway): `pnpm prototype:chat` starts Debussy (console in dev mode) for a throwaway instance whose `claude` is
// scripts/prototype-chat/claude.py, plays a five-run conversation in a session named « cartes » (the last run goes on for half an
// hour, and a message told meanwhile waits for the next), and prints the URL of its page with each variant (`?variant=`). Ctrl-C stops
// everything and removes the throwaway folders.
import { execFileSync, spawn } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const core = join(here, "..", "..", "..");
const GATEWAY = 3151;
const CONSOLE = 3150;
const tmp = mkdtempSync(join(tmpdir(), "debussy-prototype-chat-"));
const instance = join(tmp, "instance");
execFileSync("mkdir", ["-p", instance]);
writeFileSync(join(instance, "debussy.toml"), '[instance]\nid = "proto"\nname = "Prototype"\nversion = "0.0.0"\n');
const env = { ...process.env, DEBUSSY_RUNTIME: join(tmp, "runtime"), DEBUSSY_CLAUDE: join(here, "claude.py"), DEBUSSY_INSTANCE: instance };

const debussy = spawn("uv", ["run", "debussy", "start", "--dev", "--gateway-port", String(GATEWAY), "--console-port", String(CONSOLE)], { cwd: core, env, stdio: "inherit" });
const stop = () => { debussy.kill("SIGINT"); setTimeout(() => { rmSync(tmp, { recursive: true, force: true }); process.exit(0); }, 3000); };
process.on("SIGINT", stop);
process.on("SIGTERM", stop);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(url) {
  for (;;) {
    try { if ((await fetch(url)).ok) return; } catch { /* not up yet */ }
    await sleep(500);
  }
}
const cli = (...args) => execFileSync("uv", ["run", "debussy", ...args], { cwd: core, env, encoding: "utf8" });
async function settled(name) {
  for (;;) {
    const { runs } = await (await fetch(`http://127.0.0.1:${GATEWAY}/sessions/${name}`)).json();
    if (runs.length && runs.at(-1).ended_at) return;
    await sleep(500);
  }
}

await until(`http://127.0.0.1:${GATEWAY}/health`);
cli("session", "tell", "--create", "--name", "cartes", "--title", "Trier les cartes par date", "--role", "dev",
  "Regarde pourquoi la liste des cartes ne trie pas par date, et propose un correctif.");
await settled("cartes");
for (const text of ["Vas-y, applique-le, et lance toute la suite.", "Ouvre la PR contre v5.", "Passe par le connecteur GitHub alors."]) {
  cli("session", "tell", "--name", "cartes", text);
  await settled("cartes");
}
// A fifth run that goes on for half an hour (the fake's last script), and a message told meanwhile: it waits for the next run.
cli("session", "tell", "--name", "cartes", "Pendant que la CI tourne, relis la PR : il manque un test ?");
for (;;) {
  const { runs } = await (await fetch(`http://127.0.0.1:${GATEWAY}/sessions/cartes`)).json();
  if (runs.length === 5 && runs.at(-1).status === "running") break;
  await sleep(500);
}
await sleep(1500);
cli("session", "tell", "--name", "cartes", "Et ajoute une ligne au CHANGELOG.");
const { session } = await (await fetch(`http://127.0.0.1:${GATEWAY}/sessions/cartes`)).json();
await until(`http://127.0.0.1:${CONSOLE}/`);
console.log(`\nPROTOTYPE: the conversation is played. Its page, a variant each (← → in the page, or the bar at the bottom):`);
for (const v of ["actuel", "A", "B", "C", "D"]) console.log(`  http://127.0.0.1:${CONSOLE}/sessions/${session.id}?variant=${v}`);
console.log("Ctrl-C stops it.\n");
