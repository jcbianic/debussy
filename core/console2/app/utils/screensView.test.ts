import { test } from "node:test";
import assert from "node:assert/strict";
import { pinTarget, presentScreens, sameConfig, screenCombos, screenNotes, screenPins, screenPrefix, shotIsStale, toggledReview } from "./screensView.ts";
import type { ArtifactComment, ShotKey, VisualEvidence } from "../data/types.ts";

const key = { id: "k1", name: "Accueil", commit: "h1", devices: ["mobile", "desktop"], langs: ["fr", "en"], themes: ["light"] } as unknown as ShotKey;
const visual = { head: "h2", keys: [key, { ...key, id: "k2", commit: "h2" }] } as unknown as VisualEvidence;
const note = (id: string, target: string, over: Partial<ArtifactComment> = {}): ArtifactComment => ({ id, scope: "screen", target, text: id, atMin: 0, status: "draft", ...over });

test("fraîcheur : périmée quand la branche a avancé", () => {
  assert.equal(shotIsStale(visual, key), true);
  assert.equal(shotIsStale(visual, visual.keys[1]!), false);
  assert.equal(shotIsStale(undefined, key), false);
});

test("configurations : appareil × langue × thème", () => {
  assert.equal(screenCombos(key).length, 4);
  assert.deepEqual(screenCombos(key)[0], { d: "mobile", l: "fr", t: "light" });
  assert.deepEqual(screenCombos(undefined), []);
  assert.equal(sameConfig({ d: "mobile", l: "fr", t: "light" }, "mobile", "fr", "light"), true);
  assert.equal(sameConfig({ d: "mobile", l: "fr", t: "light" }, "desktop", "fr", "light"), false);
});

test("retours ancrés : seulement cette clé, numérotés quand ils ont une position dans la configuration choisie", () => {
  const prefix = screenPrefix("k1", "mobile", "fr", "light");
  assert.equal(prefix, "k1|mobile|fr|light");
  const list = [
    note("free", prefix),
    note("pin1", pinTarget(prefix, 10, 20)),
    note("other-cfg", pinTarget(screenPrefix("k1", "desktop", "fr", "light"), 5, 5)),
    note("pin2", pinTarget(prefix, 30, 40)),
    note("other-key", pinTarget(screenPrefix("k2", "mobile", "fr", "light"), 1, 1)),
    note("piste", "k1|x", { scope: "piste" }),
  ];
  const notes = screenNotes(list, "k1", prefix);
  assert.deepEqual(notes.map((r) => r.c.id), ["free", "pin1", "other-cfg", "pin2"]);
  assert.deepEqual(notes.map((r) => r.n), [0, 1, 0, 2]);
  assert.deepEqual(notes.map((r) => r.here), [true, true, false, true]);
  assert.equal(notes[0]!.cfg, "Mobile · FR · Clair");
  assert.deepEqual(screenPins(notes), [{ x: 10, y: 20, n: 1 }, { x: 30, y: 40, n: 2 }]);
});

test("un préfixe ne vaut pas un préfixe plus long (fr / fr2)", () => {
  const notes = screenNotes([note("a", "k1|mobile|fr2|light")], "k1", "k1|mobile|fr|light");
  assert.equal(notes[0]!.here, false);
});

test("revue : re-cliquer la revue choisie la retire", () => {
  assert.deepEqual([toggledReview(undefined, "ok"), toggledReview("ok", "ok"), toggledReview("retry", "ok"), toggledReview("ok", "retry")], ["ok", undefined, "ok", "retry"]);
});

test("présentation : clés, fraîcheur et revue par clé", () => {
  const vm = presentScreens({ visual, comments: [], draftCount: 2, reviews: { k2: "ok" } });
  assert.deepEqual([vm.keys.length, vm.draftCount, vm.stale(vm.keys[0]!), vm.stale(vm.keys[1]!), vm.review(vm.keys[1]!), vm.review(vm.keys[0]!)], [2, 2, true, false, "ok", undefined]);
  assert.deepEqual(presentScreens({ visual: undefined, comments: [], draftCount: 0, reviews: {} }).keys, []);
});
