// `node scripts/demo.mjs <absolute out folder>`, from core/console: the recipe `demo` of a board's card. It plays the demo walks the card adds or changes
// (`e2e/demo/*.demo.mjs`) twice, and leaves in <out> one `manifeste.toml` and the before and after captures or clips of each walk (`demoShot`, `demoClip`). The after pass plays on the
// card's tree; the before pass on a tree detached at the card's base (the merge-base with origin/HEAD), made here and removed before it ends.
// A walk says what to show; this script says where: E2E_SIDE, E2E_REF and E2E_CORE (the core whose code the walk's instance runs). On any failure it
// exits non-zero: the recipe deposits nothing.
import { spawn, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { isAbsolute, join, relative, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { onKilled } from "../e2e/env.mjs";

const USAGE = "usage: node scripts/demo.mjs <absolute out folder>";
const WALK = /^core\/console\/e2e\/demo\/[^/]+\.demo\.mjs$/;

/**
 * The plan, from the facts read in git (pure): `steps` in order, `cleanup` to run last whatever happened. A step is a command (`argv`, `cwd`, `env`)
 * or a file to write; it is refused when the card cannot be shown: a modified tree, no base, no walk of the card.
 */
export function demoSteps({ argv, root, consoleDir, baseDir, head, base, dirty, changed }) {
  if (argv.length !== 1 || !isAbsolute(argv[0])) throw new Error(USAGE);
  const out = argv[0];
  if (dirty) throw new Error("the tree has uncommitted changes: the demo is of a commit, commit first");
  if (base === head) throw new Error("the card's base is its own commit: nothing to compare (merge-base with origin/HEAD)");
  const walks = changed.filter((f) => WALK.test(f)).map((f) => relative("core/console", f));
  if (!walks.length) throw new Error("the card adds or changes no demo walk: write one as e2e/demo/<name>.demo.mjs, in the card's commits, for the screen it changes");
  const pass = (label, env) => ({ label, argv: ["node", "--test", ...walks], cwd: consoleDir, env: { E2E_SHOTS: out, ...env } });
  return {
    steps: [
      { label: "manifest", write: join(out, "manifeste.toml"), text: `commit = "${head}"\n` },
      pass("after", { E2E_SIDE: "after" }),
      { label: "prune", argv: ["git", "worktree", "prune"], cwd: root },   // only orphan records: the clone is shared with other runs, whose trees stay
      { label: "tree", argv: ["git", "worktree", "add", "--detach", baseDir, base], cwd: root },
      { label: "install", argv: ["pnpm", "install", "--frozen-lockfile", "--prefer-offline"], cwd: join(baseDir, "core", "console") },
      pass("before", { E2E_SIDE: "before", E2E_REF: base.slice(0, 7), E2E_CORE: join(baseDir, "core") }),   // the card's walks, the base's code
    ],
    cleanup: [{ label: "cleanup", argv: ["git", "worktree", "remove", "--force", baseDir], cwd: root }],
  };
}

/** Runs the steps in order and stops at the first failure; the cleanup runs in any case. Returns the status of the failure, else 0. */
export async function runPlan({ steps, cleanup }, exec) {
  let status = 0;
  try {
    for (const step of steps) if ((status = await exec(step)) !== 0) break;
  } finally {
    for (const step of cleanup) await exec(step);
  }
  return status;
}

const git = (cwd, ...args) => spawnSync("git", args, { cwd, encoding: "utf8" });
const out = (cwd, ...args) => {
  const r = git(cwd, ...args);
  if (r.status !== 0) throw new Error(`git ${args.join(" ")}: ${r.stderr.trim()}`);
  return r.stdout.trim();
};

async function main() {
  const consoleDir = process.cwd();
  const root = out(consoleDir, "rev-parse", "--show-toplevel");
  const head = out(root, "rev-parse", "HEAD");
  const base = out(root, "merge-base", "HEAD", "origin/HEAD");
  const changed = out(root, "diff", "--name-only", "--diff-filter=AMR", base, "HEAD").split("\n").filter(Boolean);
  const dirty = out(root, "status", "--porcelain") !== "";
  const baseDir = mkdtempSync(join(tmpdir(), "debussy-demo-base-"));
  let child;
  const exec = (step) => new Promise((done) => {
    console.error(`demo: ${step.label}`);
    if (step.write) { mkdirSync(resolve(step.write, ".."), { recursive: true }); writeFileSync(step.write, step.text); return done(0); }
    child = spawn(step.argv[0], step.argv.slice(1), { cwd: step.cwd, env: { ...process.env, ...step.env }, stdio: "inherit" });
    child.once("error", (e) => { console.error(e.message); done(127); });
    child.once("exit", (status) => done(status ?? 1));
  });
  let plan;
  try { plan = demoSteps({ argv: process.argv.slice(2), root, consoleDir, baseDir, head, base, dirty, changed }); } catch (e) { rmSync(baseDir, { recursive: true, force: true }); throw e; }
  // Killed: the child goes, then the tree of the base (a folder the clone's registry still names, until the next `prune`).
  onKilled(async () => { child?.kill("SIGTERM"); for (const step of plan.cleanup) await exec(step); rmSync(baseDir, { recursive: true, force: true }); });
  const status = await runPlan(plan, exec);
  rmSync(baseDir, { recursive: true, force: true });
  process.exit(status);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((e) => { console.error(e.message); process.exit(2); });
}
