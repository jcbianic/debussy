import { test } from "node:test";
import assert from "node:assert/strict";
import { freshKeys, MAX_SEEN, nextSeen, parseLastCard, parseSeen, resumeOf } from "./homeMemory.ts";

const NOW = Date.parse("2026-10-28T10:30:00.000Z");
const MIN = 60_000;

test("parseLastCard : une fiche et l'instant où elle a été ouverte", () => {
  assert.deepEqual(parseLastCard(JSON.stringify({ task: "si-0142", at: NOW })), { task: "si-0142", at: NOW });
});

test("parseLastCard : tout ce qui n'a pas la bonne forme est ignoré, sans erreur", () => {
  for (const raw of [null, undefined, "", "pas du json", "null", "[]", "42", '{"task":""}', '{"task":7,"at":1}', '{"task":"a"}', '{"task":"a","at":"hier"}', '{"task":"a","at":null}']) {
    assert.equal(parseLastCard(raw), undefined, String(raw));
  }
});

const cards = [{ task: "si-0142", context: "self", title: "Titre 142" }, { task: "da-1", context: "data", title: "Titre da" }];

test("resumeOf : la carte retrouvée, avec son titre, son contexte et le temps écoulé", () => {
  assert.deepEqual(resumeOf({ task: "si-0142", at: NOW - 12 * MIN }, cards, "all", NOW), { task: "si-0142", title: "Titre 142", context: "self", agoMin: 12 });
});

test("resumeOf : rien quand la carte a disparu ou sort du contexte choisi", () => {
  assert.equal(resumeOf(undefined, cards, "all", NOW), undefined);
  assert.equal(resumeOf({ task: "inconnue", at: NOW }, cards, "all", NOW), undefined);
  assert.equal(resumeOf({ task: "si-0142", at: NOW }, cards, "data", NOW), undefined);
  assert.equal(resumeOf({ task: "da-1", at: NOW }, cards, "data", NOW)?.task, "da-1");
});

test("resumeOf : un instant dans le futur (horloge décalée) ne donne pas de durée négative", () => {
  assert.equal(resumeOf({ task: "si-0142", at: NOW + 5 * MIN }, cards, "all", NOW)!.agoMin, 0);
});

test("parseSeen : la liste des clés vues à la visite précédente ; vide est une visite sans rien", () => {
  assert.deepEqual(parseSeen(JSON.stringify(["a:v1", "b:b:2026"])), ["a:v1", "b:b:2026"]);
  assert.deepEqual(parseSeen("[]"), []);
  assert.deepEqual(parseSeen(JSON.stringify(["a", 7, null, "", "b"])), ["a", "b"]);
});

test("parseSeen : rien de lisible veut dire pas de visite précédente, sans erreur", () => {
  for (const raw of [null, undefined, "", "pas du json", "null", "{}", '{"a":1}', "42", '"a"']) assert.equal(parseSeen(raw), undefined, String(raw));
});

test("parseSeen : au plus MAX_SEEN clés, les premières (les plus récentes)", () => {
  const many = Array.from({ length: MAX_SEEN + 50 }, (_, i) => `k${i}`);
  const seen = parseSeen(JSON.stringify(many))!;
  assert.equal(seen.length, MAX_SEEN);
  assert.equal(seen[0], "k0");
});

test("freshKeys : ce qui est apparu depuis la visite précédente", () => {
  assert.deepEqual([...freshKeys(["a:v1", "b:v1", "c:v2"], ["a:v1", "b:v1"])], ["c:v2"]);
  assert.deepEqual([...freshKeys(["a:v1"], ["a:v1", "z:v1"])], []);
  assert.deepEqual([...freshKeys(["a:v2"], ["a:v1"])], ["a:v2"]); // un nouveau cadrage a une nouvelle clé
});

test("freshKeys : jamais de « nouveau » à la toute première visite, mais une visite vide marque tout", () => {
  assert.equal(freshKeys(["a:v1", "b:v1"], undefined).size, 0);
  assert.deepEqual([...freshKeys(["a:v1"], [])], ["a:v1"]);
});

test("nextSeen : les clés d'aujourd'hui d'abord, puis les plus anciennes, sans doublon", () => {
  assert.deepEqual(nextSeen(["a", "b"], ["c", "a"]), ["c", "a", "b"]);
  assert.deepEqual(nextSeen(undefined, ["a", "b"]), ["a", "b"]);
  assert.deepEqual(nextSeen(["a"], []), ["a"]);
});

test("nextSeen : au plus MAX_SEEN clés, les plus anciennes sortent d'abord", () => {
  const old = Array.from({ length: MAX_SEEN }, (_, i) => `old${i}`);
  const next = nextSeen(old, ["new1", "new2"]);
  assert.equal(next.length, MAX_SEEN);
  assert.deepEqual(next.slice(0, 2), ["new1", "new2"]);
  assert.equal(next.includes(`old${MAX_SEEN - 1}`), false);
  assert.equal(next.includes(`old${MAX_SEEN - 3}`), true);
});
