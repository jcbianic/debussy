// Seeds the demo instance: the git repository of the board, the board « Debussy », then the cards. Ids: #1 is the card that waits at « To
// validate » (`checked`: its screenshots are deposited by lib/capter.mjs, which takes them first), #2…#6 the others, walked by the CLI to the
// states of OTHERS_PATH; the card the Director creates on camera will be #7 (`fresh`).
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { BOARD, OTHERS_PATH, boardToml, text } from "./donnees.mjs";

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/** The board's repository: a bare one standing for GitHub's (`origin`) and its clone where Debussy looks for it (the instance's runtime,
 *  clones/<board>), its trunk `main` and the branch `card-<n>` of the checked card, a stylesheet changed (fixtures/depot). */
function repository(root, fixtures, card) {
  const origin = join(root, "depot.git"), clone = join(root, "runtime", "clones", BOARD);
  const git = (cwd, ...args) => {
    const r = spawnSync("git", ["-c", "user.name=Bach", "-c", "user.email=bach@demo.invalid", "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false", ...args], { cwd, encoding: "utf8" });
    if (r.status !== 0) throw new Error(`git ${args.join(" ")}: ${r.stderr}`);
  };
  mkdirSync(dirname(clone), { recursive: true });
  git(root, "init", "-q", "--bare", origin);
  git(root, "clone", "-q", origin, clone);
  const css = join(clone, "console", "app", "assets", "css");
  mkdirSync(css, { recursive: true });
  cpSync(join(fixtures, "depot", "main", "board.css"), join(css, "board.css"));
  git(clone, "add", "-A");
  git(clone, "commit", "-q", "-m", "The board's stylesheet");
  git(clone, "push", "-q", "origin", "main");
  git(clone, "switch", "-q", "-c", `card-${card}`);
  cpSync(join(fixtures, "depot", "branche", "board.css"), join(css, "board.css"));
  git(clone, "commit", "-q", "-am", "The board in the console's theme");
  git(clone, "push", "-q", "origin", `card-${card}`);
  git(clone, "switch", "-q", "main");
}

export async function seed(inst, lang, fixtures) {
  const t = text(lang), F = (f) => join(fixtures, lang, f), x = inst.debussy;
  repository(dirname(inst.instance), fixtures, 1);
  writeFileSync(join(inst.instance, "boards", `${BOARD}.toml`), boardToml(lang));
  inst.adopt("board", BOARD);
  for (let i = 0; ; i++) { try { x("board", "show", "--id", BOARD); break; } catch (e) { if (i > 100) throw e; await wait(300); } }

  // An instance session, as the Director opens one from the Instance page: a new instance otherwise says it has none on the home page.
  await inst.instanceSession(lang === "fr" ? "Veille sur l'instance pendant la démo." : "Watch over the instance during the demo.");
  await wait(4000);

  const create = ([title, brief]) => String(JSON.parse(x("card", "create", "--board", BOARD, "--title", title, "--brief", brief, "--json")).id);
  const seen = (id) => String(JSON.parse(x("card", "show", "--id", id, "--json")).seen);
  const order = ["framing", "go", "plan", "implement", "review", "proof"];
  const step = {
    go: (id) => { x("card", "artifact", "--id", id, "--type", "framing", "--file", F("framing.md")); x("card", "state", "--id", id, "--to", "go"); },
    plan: (id) => { x("card", "decide", "--id", id, "--decision", "framing", "--option", "go", "--seen", seen(id)); x("card", "state", "--id", id, "--to", "plan"); },
    implement: (id) => { x("card", "artifact", "--id", id, "--type", "build-plan", "--file", F("plan.md")); x("card", "state", "--id", id, "--to", "implement"); },
    review: (id, n) => { x("card", "artifact", "--id", id, "--type", "pr", "--url", `https://github.com/example/debussy/pull/${n}`, "--title", `PR #${n}`); x("card", "state", "--id", id, "--to", "review"); },
    proof: (id) => { x("card", "artifact", "--id", id, "--type", "review", "--file", F("review.md")); x("card", "state", "--id", id, "--to", "proof"); },
    landing: (id) => {
      x("card", "state", "--id", id, "--to", "validation"); x("card", "artifact", "--id", id, "--type", "demo", "--file", F("demo.md"));
      x("card", "decide", "--id", id, "--decision", "validation", "--option", "ok", "--seen", seen(id)); x("card", "state", "--id", id, "--to", "landing");
    },
  };
  const walk = (id, at, n) => { for (const s of [...order, "landing"].slice(1, [...order, "landing"].indexOf(at) + 1)) step[s](id, n); };

  // The checked card, up to « Proof »: its screenshots and « To validate » come from its handler, once lib/capter.mjs has taken them.
  const checked = create(t.checked);
  if (checked !== "1") throw new Error(`the checked card is #${checked}, not #1: the instance was not empty`);
  walk(checked, "proof", 99);
  const others = [];
  for (const [i, card] of t.others.entries()) {
    const id = create(card), [at, n] = OTHERS_PATH[i];
    walk(id, at, n);
    others.push(id);
  }
  return { checked, others, fresh: String(others.length + 2) };
}
