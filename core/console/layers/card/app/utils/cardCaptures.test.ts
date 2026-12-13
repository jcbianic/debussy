import { test } from "node:test";
import assert from "node:assert/strict";
import { cardCaptureKeys, cardCaptureSteps, cardStepState, cardStepsTally, cardStepSaid, cardCaptureKeyRows, cardCaptureKeyMatches, cardCaptureKeyJump, cardConfigIcons, cardConfigsShown, cardSweepAt, cardConfigText, cardProofsPaired, cardShotPath, cardShotAt, cardCaptureOffer, cardClipNote } from "./cardCaptures.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("a version's proofs are grouped by key in the plan's order, a config is read as words, and the zoom steps stop at its ends", () => {
  const p = (key: string, config: string, both: boolean) => ({ key, label: key, expect: "e", config, reference: false, mark: null, before: both ? ({ id: 1 } as never) : null, after: both ? ({ id: 2 } as never) : null });
  const proofs = [p("a", "d=m,t=dark", true), p("b", "", false), p("a", "d=x,t=light", false)];
  const keys = cardCaptureKeys(proofs);
  assert.deepEqual(keys.map((k) => [k.key, k.proofs.length]), [["a", 2], ["b", 1]]);
  assert.equal(cardProofsPaired(proofs), 1);
  assert.equal(cardConfigText("device=mobile,theme=dark", FR_TONGUE), "mobile · dark");
  assert.equal(cardConfigText("", FR_TONGUE), "sans axe");
});

test("the curtain is placed as a rounded per cent of the frame, kept between 0 and 100, and 50 when the frame has no width", () => {
  const rect = { left: 100, width: 200 };
  assert.equal(cardSweepAt(160, rect), 30);
  assert.equal(cardSweepAt(251, rect), 76);
  assert.equal(cardSweepAt(50, rect), 0);
  assert.equal(cardSweepAt(900, rect), 100);
  assert.equal(cardSweepAt(10, { left: 0, width: 0 }), 50);
});

const stepProof = (key: string, config: string, reference: boolean, mark: "conform" | "adjust" | null = null) => ({ key, label: key.toUpperCase(), expect: "", config, reference, mark, before: null, after: null });

test("the walk goes key by key, each key's reference config first and the others in their order", () => {
  const keys = cardCaptureKeys([stepProof("a", "x=2", false), stepProof("a", "x=1", true), stepProof("a", "x=3", false), stepProof("b", "y=1", false)]);
  const steps = cardCaptureSteps(keys);
  assert.deepEqual(steps.map((s) => `${s.key.key}:${s.proof.config}`), ["a:x=1", "a:x=2", "a:x=3", "b:y=1"], "no reference: the first stands in");
});

test("a config's state is its latest mark waiting to be sent, else the proof's, and says what waits", () => {
  const p = stepProof("a", "", true, "conform");
  const item = (mark?: "conform" | "adjust", text = "") => ({ artifact: 1, type: "s", version: 1, text, ...(mark ? { mark } : {}) });
  assert.deepEqual(cardStepState(p, []), { mark: "conform", pending: false, note: false });
  assert.deepEqual(cardStepState(p, [item("adjust"), item("conform")]), { mark: "conform", pending: true, note: false }, "the last waiting mark wins");
  assert.deepEqual(cardStepState(p, [item("adjust"), item(undefined, "mot")]), { mark: "adjust", pending: true, note: true });
  assert.deepEqual(cardStepState(stepProof("a", "", true), [item(undefined, "mot")]), { mark: undefined, pending: false, note: true }, "a text alone leaves the sent mark, none here");
});

test("the tally counts conform, adjust and none, and how many configs wait to be sent", () => {
  const states = [{ mark: "conform" as const, pending: true, note: false }, { mark: "adjust" as const, pending: false, note: false }, { pending: false, note: true }, { pending: false, note: false }];
  assert.deepEqual(cardStepsTally(states), { conform: 1, adjust: 1, none: 2, pending: 2 });
});

test("a config's state is said in words for a label", () => {
  const tongue = tongueOf("fr");
  assert.equal(cardStepSaid({ mark: "adjust", pending: true, note: false }, tongue), "à ajuster, en attente d'envoi");
  assert.equal(cardStepSaid({ pending: false, note: false }, tongue), "sans avis");
  assert.equal(cardStepSaid({ pending: false, note: true }, tongue), "sans avis, commentaire en attente");
});

const walkRow = (pos: number, key: string, keyLabel: string, mark?: "conform" | "adjust", pending = false) => ({ pos, key, keyLabel, where: "x", state: { mark, pending, note: false } });

const walk = [walkRow(0, "a", "Connexion", "conform"), walkRow(1, "a", "Connexion", undefined, true), walkRow(2, "b", "Éléphant"), walkRow(3, "c", "Carte", "adjust")];

test("the key rows count each key's appraised configs and start at its reference config", () => {
  const rows = cardCaptureKeyRows(walk);
  assert.deepEqual(rows.map((r) => [r.n, r.key, r.label, r.pos, r.configs, r.appraised]), [[1, "a", "Connexion", 0, 2, 1], [2, "b", "Éléphant", 2, 1, 0], [3, "c", "Carte", 3, 1, 1]]);
  assert.deepEqual(rows[0]!.states.map((s) => [s.mark, s.pending]), [["conform", false], [undefined, true]]);
});

test("the key filter ignores accents and case and matches a number's start", () => {
  const rows = cardCaptureKeyRows(walk);
  assert.deepEqual(cardCaptureKeyMatches(rows, "ele").map((r) => r.key), ["b"]);
  assert.deepEqual(cardCaptureKeyMatches(rows, "CARTE").map((r) => r.key), ["c"]);
  assert.deepEqual(cardCaptureKeyMatches(rows, "2").map((r) => r.key), ["b"]);
  assert.deepEqual(cardCaptureKeyMatches(rows, "  ").map((r) => r.key), ["a", "b", "c"]);
  assert.deepEqual(cardCaptureKeyMatches(rows, "zzz"), []);
});

test("⇧→ from the last key goes to Tout vu and ⇧← from Tout vu to the last key's reference config", () => {
  assert.equal(cardCaptureKeyJump(walk, 0, 1), 2, "next key's reference");
  assert.equal(cardCaptureKeyJump(walk, 1, 1), 2);
  assert.equal(cardCaptureKeyJump(walk, 3, 1), 4, "Tout vu");
  assert.equal(cardCaptureKeyJump(walk, 4, -1), 3, "the last key");
  assert.equal(cardCaptureKeyJump(walk, 4, 1), 4);
  assert.equal(cardCaptureKeyJump(walk, 1, -1), 0, "a key's other config goes back to its own reference");
  assert.equal(cardCaptureKeyJump(walk, 0, -1), 0);
  assert.equal(cardCaptureKeyJump(walk, 3, -1), 2);
});

test("known config values read as icons, any other as text", () => {
  assert.deepEqual(cardConfigIcons("device=mobile,theme=dark"), [{ icon: "i-lucide-smartphone" }, { icon: "i-lucide-moon" }]);
  assert.deepEqual(cardConfigIcons("device=desktop,theme=light"), [{ icon: "i-lucide-monitor" }, { icon: "i-lucide-sun" }]);
  assert.deepEqual(cardConfigIcons("appareil=bureau,theme=sombre"), [{ icon: "i-lucide-monitor" }, { icon: "i-lucide-moon" }]);
  assert.deepEqual(cardConfigIcons("device=mobile,lang=en"), [{ icon: "i-lucide-smartphone" }, { text: "en" }]);
  assert.deepEqual(cardConfigIcons("tablet"), [{ text: "tablet" }]);
  assert.deepEqual(cardConfigIcons(""), [], "no axis: nothing to draw, the caller says it");
});

test("past six configs the rest goes behind +n and the current one stays shown", () => {
  const ps = Array.from({ length: 9 }, (_, i) => ({ config: `c=${i}` }));
  assert.deepEqual(cardConfigsShown(ps.slice(0, 6), ps[0]!, 6), { shown: ps.slice(0, 6), rest: [] });
  const first = cardConfigsShown(ps, ps[1]!, 6);
  assert.deepEqual(first.shown, ps.slice(0, 6));
  assert.deepEqual(first.rest, ps.slice(6));
  const far = cardConfigsShown(ps, ps[8]!, 6);
  assert.deepEqual(far.shown, [...ps.slice(0, 5), ps[8]!], "the current takes the last visible place");
  assert.deepEqual(far.rest, ps.slice(5, 8));
  assert.deepEqual(cardConfigsShown(ps, ps[5]!, 6).shown, ps.slice(0, 6), "the sixth is already in");
});

test("309:C2 a step of the walk has an address that names its version, key and config, and reads back", () => {
  const shot = { type: "screens", version: 2, key: "la carte", config: "device=mobile,theme=dark", label: "" };
  const path = cardShotPath(7, shot);
  assert.equal(path, "/cards/7?vue=screens#shot=2:la%20carte:device%3Dmobile%2Ctheme%3Ddark");
  assert.deepEqual(cardShotAt(path.slice(path.indexOf("#"))), { version: 2, key: "la carte", config: "device=mobile,theme=dark" });
  assert.deepEqual(cardShotAt("#shot=1:home:"), { version: 1, key: "home", config: "" });
  for (const bad of ["", "#L12", "#shot=x:home:", "#shot=1:home", "#shot=1:%E0%A4%A:", "#shot=1:home:%E0"]) assert.equal(cardShotAt(bad), null);
});

test("507:C3 a clip offers neither the curtain nor a zone, a missing side says so, two images (a GIF among them) offer all", () => {
  const f = (name: string) => ({ name }) as never;
  const offer = (before: string | null, after: string | null) => {
    const shots = [before, after].map((n) => (n ? f(n) : null));
    return cardCaptureOffer({ before: shots[0], after: shots[1] } as never, shots.map((shot) => ({ shot })));
  };
  assert.deepEqual(offer("a-before.webm", "a-after.webm"), { clip: true, sweepWhy: "clip", zones: false });
  assert.deepEqual(offer("a.png", "a.MP4"), { clip: true, sweepWhy: "clip", zones: false }, "one clip among the sides is enough");
  assert.deepEqual(offer(null, "a.webm"), { clip: true, sweepWhy: "clip", zones: false });
  assert.deepEqual(offer(null, "a.png"), { clip: false, sweepWhy: "missing", zones: true });
  assert.deepEqual(offer("a.gif", "b.png"), { clip: false, sweepWhy: "", zones: true });
  assert.deepEqual(offer(null, null), { clip: false, sweepWhy: "missing", zones: false });
});

test("a clip's note follows the instant shown while it is empty or only the last seed, and a written text is left alone (card 507)", () => {
  assert.equal(cardClipNote("", "", "à 0:12 : "), "à 0:12 : ");
  assert.equal(cardClipNote("à 0:12 : ", "à 0:12 : ", "à 0:30 : "), "à 0:30 : ");
  assert.equal(cardClipNote("à 0:12 : le fond saute", "à 0:12 : ", "à 0:30 : "), "à 0:12 : le fond saute");
  assert.equal(cardClipNote("mon texte", "", "à 0:05 : "), "mon texte");
  assert.equal(cardClipNote("à 0:30 : ", "à 0:30 : ", ""), "");   // back at 0: the seed goes
});
