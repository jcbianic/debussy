// What the journal's utils write, in the reader's language: French is the reference (journal.test.ts says it), English is here.
// A plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { dayLabel } from "./format.ts";
import { journalDuration, journalFold, journalLineText, type JournalEpisode, type JournalLine } from "./journal.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

test("a line is said in the reader's language, a board's too, a kind the card type names as it names it", () => {
  const says = (tongue: typeof fr, kind: string, text: string, owner = "card:1") => journalLineText({ owner, kind, text }, tongue);
  assert.equal(says(fr, "created", "Le tableau"), "a créé la carte « Le tableau »");
  assert.equal(says(en, "created", "The table"), "created the card « The table »");
  assert.equal(says(en, "archived", ""), "archived the card");
  assert.equal(says(en, "archived", "duplicate"), "archived the card: duplicate");
  assert.equal(says(en, "split", "cut in 2 : 2, 3"), "cut the card into sub-cards: 2, 3");
  assert.equal(says(en, "created", "Ops", "board:b"), "recorded the board « Ops »");
  assert.equal(journalLineText({ owner: "card:1", kind: "state", text: "build", state_label: "Build" }, en), "moved the card to Build");
  assert.equal(journalLineText({ owner: "card:1", kind: "mine", text: "x", label: "Mine" }, en), "Mine : x");
});

test("days and durations are said in the reader's language", () => {
  const now = Date.parse("2026-11-09T12:00:00Z");
  assert.deepEqual([fr, en].map((t) => [dayLabel("2026-11-09", now, "UTC", t), dayLabel("2026-11-08", now, "UTC", t)]), [["Aujourd'hui", "Hier"], ["Today", "Yesterday"]]);
  assert.equal(dayLabel("2026-11-07", now, "UTC", fr), "samedi 7 novembre");
  assert.equal(dayLabel("2026-11-07", now, "UTC", en), "Saturday, November 7");
  assert.deepEqual([20, 600, 7800, 93600].map((s) => journalDuration(s, fr)), ["moins d'une minute", "10 min", "2 h 10", "1 j 2 h"]);
  assert.deepEqual([20, 600, 7800, 93600].map((s) => journalDuration(s, en)), ["under a minute", "10 min", "2 h 10", "1 d 2 h"]);
});

test("the traces of an episode are counted, each word agreeing with its number, at 0, 1 and 2", () => {
  const trace = (id: number, role: string, more: Partial<JournalLine> = {}) => ({ id, at: `2026-11-09T10:0${id}:00Z`, actor: "agent", owner: "card:1", kind: "artifact", text: "f", weight: "trace", role, file: null, ...more }) as unknown as JournalLine;
  const episode = (lines: JournalLine[]): JournalEpisode => ({ id: 1, owner: "card:1", side: "others", day: "2026-11-09", lines });
  const deposit = (id: number) => trace(id, "attaches", { file: { name: `f${id}`, label: "L", image: false } as never });
  const parts = (n: number, tongue: typeof fr) => journalFold(episode([...Array.from({ length: n }, (_, i) => deposit(i)), ...Array.from({ length: n }, (_, i) => trace(10 + i, "reports")), ...Array.from({ length: n }, (_, i) => trace(20 + i, "other"))]), tongue).parts;
  assert.deepEqual([0, 1, 2].map((n) => parts(n, fr)), [[], ["1 dépôt", "1 « où en est la carte »", "1 autre trace"], ["2 dépôts", "2 « où en est la carte »", "2 autres traces"]]);
  assert.deepEqual([0, 1, 2].map((n) => parts(n, en)), [[], ["1 deposit", "1 « where the card stands »", "1 other trace"], ["2 deposits", "2 « where the card stands »", "2 other traces"]]);
});
