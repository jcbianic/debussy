// What `demo.mjs` decides before it runs anything: its plan, from the facts it read in git, and how it runs it. Nothing here touches git or a browser.
import { test } from "node:test";
import assert from "node:assert/strict";
import { demoSteps, runPlan } from "./demo.mjs";

const FACTS = {
  argv: ["/out/demo"], root: "/repo", consoleDir: "/repo/core/console", baseDir: "/tmp/debussy-demo-base-x",
  head: "h".repeat(40), base: "b".repeat(40), dirty: false,
  changed: ["core/console/e2e/demo/captures.demo.mjs", "core/console/app/pages/index.vue", "core/console/e2e/demo/helper.mjs"],
};
const plan = (over = {}) => demoSteps({ ...FACTS, ...over });

test("the out folder is the one argument, absolute; anything else is refused with the usage", () => {
  for (const argv of [[], ["a", "b"], ["relative/dir"], [""]]) {
    assert.throws(() => plan({ argv }), /usage: node scripts\/demo\.mjs <absolute out folder>/);
  }
  assert.doesNotThrow(() => plan({ argv: ["/out/demo"] }));
});

test("a modified tree is refused, and so is a card with nothing to compare to its base", () => {
  assert.throws(() => plan({ dirty: true }), /uncommitted/);
  assert.throws(() => plan({ base: FACTS.head }), /base/);
});

test("the walks are the demo walks the card adds, changes or renames; none is refused, saying the rule", () => {
  const walks = plan().steps.find((s) => s.label === "after").argv.slice(2);
  assert.deepEqual(walks, ["e2e/demo/captures.demo.mjs"]);   // not the page, not a helper that is no walk
  assert.throws(() => plan({ changed: ["core/console/app/pages/index.vue"] }), /e2e\/demo\/<name>\.demo\.mjs/);
});

test("the manifest opens on the commit HEAD was at the start", () => {
  const [first] = plan().steps;
  assert.deepEqual(first, { label: "manifest", write: "/out/demo/manifeste.toml", text: `commit = "${"h".repeat(40)}"\n` });
});

test("the after pass runs first, on the card's own code, with no ref", () => {
  const { steps } = plan();
  const after = steps.find((s) => s.label === "after");
  assert.equal(steps.indexOf(after), 1);
  assert.deepEqual(after.argv.slice(0, 2), ["node", "--test"]);
  assert.equal(after.cwd, "/repo/core/console");
  assert.deepEqual(after.env, { E2E_SHOTS: "/out/demo", E2E_SIDE: "after" });
});

test("the before pass runs the same walks on the base's code, its short commit as ref, in a tree made at the base and removed last, even on failure", async () => {
  const { steps, cleanup } = plan();
  const labels = steps.map((s) => s.label);
  assert.deepEqual(labels, ["manifest", "after", "prune", "tree", "install", "before"]);
  const [after, prune, tree, install, before] = steps.slice(1);
  assert.deepEqual(prune.argv, ["git", "worktree", "prune"]);
  assert.deepEqual(tree.argv, ["git", "worktree", "add", "--detach", "/tmp/debussy-demo-base-x", "b".repeat(40)]);
  assert.deepEqual(install, { label: "install", argv: ["pnpm", "install", "--frozen-lockfile", "--prefer-offline"], cwd: "/tmp/debussy-demo-base-x/core/console" });
  assert.deepEqual(before.argv, after.argv);   // the same walks
  assert.equal(before.cwd, "/repo/core/console");   // the card's files: the walks do not exist at the base
  assert.deepEqual(before.env, { E2E_SHOTS: "/out/demo", E2E_SIDE: "before", E2E_REF: "b".repeat(7), E2E_CORE: "/tmp/debussy-demo-base-x/core" });
  assert.deepEqual(cleanup.map((s) => s.argv), [["git", "worktree", "remove", "--force", "/tmp/debussy-demo-base-x"]]);

  // the cleanup runs after a failure too, and the run stops there, with the failure's status
  const ran = [];
  const status = await runPlan({ steps, cleanup }, async (step) => { ran.push(step.label); return step.label === "install" ? 3 : 0; });
  assert.equal(status, 3);
  assert.deepEqual(ran, ["manifest", "after", "prune", "tree", "install", "cleanup"]);
  assert.equal(await runPlan({ steps: [], cleanup }, async () => 0), 0);
});
