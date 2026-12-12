import { test } from "node:test";
import assert from "node:assert/strict";
import { agentMentions, cardMentions, mentionAt, mentioned, mentionsPlace } from "./mentions.ts";

test("a sign at the start of a word opens a mention, and its query is what follows", () => {
  assert.deepEqual(mentionAt("dis à @re", 9), { trigger: "@", query: "re", start: 6 });
  assert.deepEqual(mentionAt("#", 1), { trigger: "#", query: "", start: 0 });
  assert.deepEqual(mentionAt("vois #7", 7), { trigger: "#", query: "7", start: 5 });
});

test("a sign inside a word, or with the caret past a space, opens nothing", () => {
  assert.equal(mentionAt("jc@bianic", 9), null);
  assert.equal(mentionAt("@re ok", 6), null);
  assert.equal(mentionAt("sans signe", 5), null);
});

test("choosing replaces the sign and its query with the id, and moves the caret after it", () => {
  assert.deepEqual(mentioned("dis à @re", 6, 9, "card-5"), { text: "dis à card-5 ", caret: 13 });
  assert.deepEqual(mentioned("a @r fin", 2, 4, "card-5"), { text: "a card-5 fin", caret: 9 });
});

const tongue = { t: (k: string, p?: Record<string, unknown>) => (k === "shell.persona.option" ? `${p!.name} — ${p!.title}` : k) };

test("393:C11 agents match by id, name or title and read « name — title » (the name alone without a title), and give « agent Name (id: id) »; cards read « Title · carte n » and give « carte Title (id: n) »", () => {
  const agents = [{ id: "card-5", name: "Recrues", title: "Product Owner" }, { id: "hr", name: "" }, { id: "sch", name: "Schubert", title: "" }];
  assert.deepEqual(agentMentions(agents, "recr", tongue), [{ id: "card-5", label: "Recrues — Product Owner", insert: "agent Recrues (id: card-5)" }]);
  assert.deepEqual(agentMentions(agents, "owner", tongue).map((m) => m.id), ["card-5"]);
  assert.deepEqual(agentMentions(agents, "h", tongue).map((m) => m.label), ["agent sans nom", "Schubert"]);
  assert.deepEqual(agentMentions(agents, "h", tongue)[0]!.insert, "agent hr");
  assert.deepEqual(cardMentions([{ id: 7, title: "Surface" }]), [{ id: "7", label: "Surface · carte 7", insert: "carte Surface (id: 7)" }]);
});

test("447 agents are found without regard to accents or case, and a small typo, the exact ones first; a short word is exact", () => {
  const agents = [{ id: "a", name: "Brahms" }, { id: "b", name: "Élodie" }, { id: "c", name: "Zélodie Bis" }, { id: "d", name: "Hugo" }];
  assert.deepEqual(agentMentions(agents, "ELO", tongue).map((m) => m.id), ["b", "c"]);
  assert.deepEqual(agentMentions(agents, "brahsm", tongue).map((m) => m.id), ["a"]); // transposition
  assert.deepEqual(agentMentions(agents, "elodei", tongue).map((m) => m.id), ["b"]);
  assert.deepEqual(agentMentions([{ id: "f", name: "Elodje" }, { id: "g", name: "Élodie" }], "elodie", tongue).map((m) => m.id), ["g", "f"]); // exact first, then approached
  assert.deepEqual(agentMentions(agents, "hux", tongue), []); // 3 letters: exact
});

// The list sits in the top layer, so its place is worked out from the card's box and the window's: 1280 × 800 unless said.
const win = { width: 1280, height: 800 };
const list = { width: 200, height: 224 };

test("465:C2 the list opens above the card when it fits there, held to the card's left and width", () => {
  assert.deepEqual(mentionsPlace({ left: 100, top: 600, bottom: 680, width: 500 }, list, win), { left: 108, bottom: 204, maxHeight: 588, maxWidth: 484 });
});

test("465:C1 a brief at the top of a window has no room above: the list opens below", () => {
  const p = mentionsPlace({ left: 100, top: 120, bottom: 220, width: 500 }, list, win);
  assert.equal(p.top, 224); assert.equal(p.bottom, undefined); assert.equal(p.maxHeight, 568);
});

test("465:C2 in a window 600 high, the list opens above when it fits and below when it does not", () => {
  const low = { width: 1280, height: 600 };
  assert.equal(mentionsPlace({ left: 100, top: 300, bottom: 380, width: 500 }, list, low).bottom, 304);
  const p = mentionsPlace({ left: 100, top: 180, bottom: 260, width: 500 }, list, low);
  assert.equal(p.top, 264); assert.equal(p.maxHeight, 328);
});

test("465:C1 when neither side is enough, the side with more room (above on a tie) keeps it, and the list scrolls", () => {
  const p = mentionsPlace({ left: 100, top: 150, bottom: 250, width: 500 }, list, { width: 1280, height: 400 });
  assert.equal(p.bottom, 254); assert.equal(p.top, undefined); assert.equal(p.maxHeight, 138);
});

test("465:C2 the list is held inside the window's right edge", () => {
  assert.equal(mentionsPlace({ left: 1200, top: 600, bottom: 680, width: 500 }, { width: 200, height: 100 }, win).left, 1072);
});
