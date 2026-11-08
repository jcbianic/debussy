import test from "node:test";
import assert from "node:assert/strict";
import type { ReleaseDetailView } from "../../contract-guildery/releases.ts";
import { buildCards, githubUrl } from "./buildCards.ts";

const gh = "https://github.com/o/r";
const d = (build: ReleaseDetailView["build"], tickets: NonNullable<ReleaseDetailView["scope"]>["tickets"] = []): ReleaseDetailView => ({
  rev: "r", at: "t", unavailable: [], row: {} as ReleaseDetailView["row"],
  scope: { direction: "", tickets }, build,
});

test("le numéro d'issue est celui que la PR ferme, jamais le numéro de PR", () => {
  const cs = buildCards(d({ integrated: false, todo: [], pulls: [
    { n: 40, title: "a", state: "open", url: `${gh}/pull/40`, issues: [7, 8] }, { n: 41, title: "b", state: "draft", url: `${gh}/pull/41` }] }));
  assert.deepEqual(cs.map((c) => [c.pr, c.issue, c.step, c.url]), [[40, 7, "review", `${gh}/pull/40`], [41, undefined, "building", `${gh}/pull/41`]]);
});

test("les issues du jalon sans PR vont en Cadrage, avec leur titre et leur lien", () => {
  const cs = buildCards(d({ integrated: false, pulls: [], todo: [5, 6] }, [{ n: 5, title: "Cinq", state: "open", url: `${gh}/issues/5`, dept: "tech" }]));
  assert.deepEqual(cs.map((c) => [c.step, c.pr, c.issue, c.title, c.url, c.dept]), [["framing", null, 5, "Cinq", `${gh}/issues/5`, "tech"], ["framing", null, 6, "#6", undefined, ""]]);
  assert.equal(new Set(cs.map((c) => c.id)).size, 2);
});

test("une PR fermée n'est pas une carte, une URL hors GitHub n'est pas un lien", () => {
  const cs = buildCards(d({ integrated: false, todo: [], pulls: [
    { n: 1, title: "x", state: "closed", url: `${gh}/pull/1` }, { n: 2, title: "y", state: "merged", url: "http://github.com/o/r/pull/2" }, { n: 3, title: "z", state: "open", url: "https://evil.example/https://github.com/" }] }));
  assert.deepEqual(cs.map((c) => [c.pr, c.step, c.url]), [[2, "delivered", undefined], [3, "review", undefined]]);
  assert.equal(githubUrl(`${gh}/pull/9`), `${gh}/pull/9`); assert.equal(githubUrl(undefined), undefined); assert.equal(githubUrl("javascript:alert(1)"), undefined);
});

test("sans section build, aucune carte", () => assert.deepEqual(buildCards(d(undefined)), []));

test("l'étape de la passerelle place la carte dans sa colonne, « à toi » sur ready", () => {
  const stages = ["building", "fixes", "review", "proving", "ready", "mergeq", "merged"] as const;
  const cs = buildCards(d({ integrated: false, todo: [], pulls: stages.map((stage, i) => ({ n: i + 1, title: stage, state: "open" as const, stage })) }));
  assert.deepEqual(cs.map((c) => c.step), ["building", "building", "review", "review", "awaiting-verdict", "landing", "delivered"]);
  assert.deepEqual(cs.map((c) => c.needsYou === true), [false, false, false, false, true, false, false]);
});
