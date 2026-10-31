// Concordance de prStage : les cas de tests/fixtures/pr_stage_cases.json sont figés sur la v1 réelle
// (bridge/console/app.js, ses fonctions extraites et exécutées dans un vm : app.js ne se charge pas sans DOM).
// Le port Python (console2/gateway/guildery_gateway/pr_stage.py) est vérifié sur les mêmes cas par
// console2/gateway/tests/test_pr_stage.py. Une évolution de prStage casse l'un ou l'autre : le port doit suivre.
// GUILDERY_PRSTAGE_FREEZE=1 réécrit « stage » dans le fichier de cas depuis app.js (à relire avant de committer).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const src = fs.readFileSync(path.join(root, "bridge/console/app.js"), "utf8");
const casesFile = path.join(root, "tests/fixtures/pr_stage_cases.json");
const cases = JSON.parse(fs.readFileSync(casesFile, "utf8"));

// The top-level declaration `const|function NAME …`, up to the next column-0 declaration or comment (continuations and closing braces are not).
function decl(name) {
  const m = new RegExp(`^(?:const|function) ${name}\\b`, "m").exec(src);
  assert.ok(m, `app.js no longer declares ${name}: prStage's inputs moved, update this test and pr_stage.py`);
  const rest = src.slice(m.index);
  const end = /\n(?=(?:const|function|let|var|\/\/) )/.exec(rest.slice(1));
  return end ? rest.slice(0, end.index + 1) : rest;
}
const NAMES = ["t", "hm", "dayhm", "ago", "dur", "itemNum", "prOwns", "prKeys", "sessionsOn", "sessionsFor", "liveVerdict", "prDemos", "prDemoMedia", "prStage"];

function stageOf(c) {
  const ctx = vm.createContext({ S: { running: c.running, verdicts: c.verdicts, demos: c.demos }, Date, Set, Math, isNaN });
  // demoIndex() attaches PRs to demos but keeps d.num, the only field prDemos reads: a plain copy stands in.
  vm.runInContext(`var demoIndex = () => (S.demos || []).map(d => ({...d}));\n${NAMES.map(decl).join("\n").replace(/^(const|function) /gm, (m, k) => (k === "const" ? "var " : "function "))}\nthis.out = prStage(${JSON.stringify(c.pr)})[0];`, ctx);
  return ctx.out;
}

if (process.env.GUILDERY_PRSTAGE_FREEZE) {
  for (const c of cases) c.stage = stageOf(c);
  fs.writeFileSync(casesFile, JSON.stringify(cases, null, 1) + "\n");
}

test("the fixtures cover every stage", () => {
  assert.deepEqual([...new Set(cases.map((c) => c.stage))].sort(), ["building", "fixes", "merged", "mergeq", "proving", "ready", "review"]);
});

for (const c of cases) test(`app.js prStage: ${c.name}`, () => assert.equal(stageOf(c), c.stage));
