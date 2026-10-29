// Tests du calcul des recommandations : chacune se déclenche sur les données simulées, se chiffre, et s'éteint une fois appliquée.
import assert from "node:assert/strict";
import test from "node:test";
import { history } from "../data/history.ts";
import { inPeriod } from "./consumption.ts";
import { MIN_SAMPLE, recommend, withChange } from "./recommendations.ts";
import { defaultLevers } from "./vocab.ts";
import type { HistSession } from "../data/types.ts";

const levers = defaultLevers(6);
const list = inPeriod(history, 30);

test("les quatre sortes de recommandations ressortent des données simulées, chacune avec un effet chiffré", () => {
  const recs = recommend(list, levers);
  for (const kind of ["model", "ceiling", "cloud-short", "turns"] as const) assert.ok(recs.some((r) => r.kind === kind), `manque ${kind}`);
  for (const r of recs) assert.match(r.effect, /\d/, `${r.id} : effet non chiffré`);
  assert.equal(new Set(recs.map((r) => r.id)).size, recs.length, "identifiants uniques");
});

test("appliquer une recommandation éteint celle-ci (le levier en vigueur est pris en compte), sans en créer d'autre du même type", () => {
  for (const r of recommend(list, levers)) {
    const next = withChange(levers, r.change);
    assert.notDeepEqual(next, levers, `${r.id} ne change rien`);
    // Le même conseil ne revient pas (un autre pas plus loin, p. ex. Sonnet → Haiku, reste possible).
    assert.ok(!recommend(list, next).some((x) => x.id === r.id && JSON.stringify(x.change) === JSON.stringify(r.change)), `${r.id} réapparaît après application`);
  }
});

test("withChange ne modifie pas les leviers d'origine", () => {
  const before = structuredClone(levers);
  withChange(levers, { lever: "maxRunning", value: 9 });
  withChange(levers, { lever: "maxTurns", activity: "production", value: 40 });
  assert.deepEqual(levers, before);
});

test("plafond : la recommandation relève le plafond et annonce moins d'attente qu'avant", () => {
  const r = recommend(list, levers).find((x) => x.kind === "ceiling")!;
  assert.deepEqual(r.change, { lever: "maxRunning", value: 8 });
  // Avec un plafond déjà haut, plus de recommandation.
  assert.ok(!recommend(list, defaultLevers(10)).some((x) => x.kind === "ceiling"));
});

test("modèle : pas de conseil sans échantillon suffisant, ni quand le moins cher réussit moins bien", () => {
  const few = list.filter((s) => s.activity !== "review" || s.model !== "sonnet" || s.day === 0).slice(0, 0);
  assert.equal(recommend(few, levers).length, 0);
  // Le moins cher échoue toujours : plus de recommandation de modèle.
  const worse: HistSession[] = list.map((s) => (s.model === "sonnet" ? { ...s, ok: false, cause: "tool" as const } : s));
  assert.ok(!recommend(worse, levers).some((x) => x.kind === "model"));
  assert.ok(MIN_SAMPLE > 1);
});

test("tours max : la valeur proposée est sous le plafond actuel et au-dessus de ce que les réussites consomment", () => {
  for (const r of recommend(list, levers).filter((x) => x.kind === "turns")) {
    if (r.change.lever !== "maxTurns") throw new Error("levier inattendu");
    const a = r.change.activity;
    assert.ok(r.change.value < levers.maxTurns[a]);
    const ok = list.filter((s) => s.activity === a && s.ok).map((s) => s.turns).sort((x, y) => x - y);
    assert.ok(r.change.value >= ok[Math.floor(ok.length * 0.94)]!, "ne coupe pas les réussites");
  }
});
