import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardTalkMark } from "../../utils/cardTalk.ts";
import TalkMarks from "./TalkMarks.vue";

const mark = (more: Partial<CardTalkMark> = {}): CardTalkMark => ({ kind: "deposit", where: "during", run: 2, message: 0, type: "framing", label: "Cadrage", form: "file", version: 2, latest: 2, state: "current", at: "2026-11-09T10:05:00Z", actor: "s", actor_name: "Vivaldi", files: [{ id: 41, name: "cadrage.md", pruned: false }], ...more });
const card = { id: 12 };

test("555:C1 a deposit says who deposited, then an encart: the label, the version, the file, a note, and a click opens that version on that file", async () => {
  const { find, findAll } = await mount(TalkMarks, { marks: [mark()], card });
  assert.match(find("[data-test=card-mark-line]")?.textContent ?? "", /\d\d:\d\d.*Vivaldi a déposé/);
  const enc = find("[data-test=card-mark]")!;
  assert.equal(enc.getAttribute("data-kind"), "deposit");
  assert.match(enc.textContent ?? "", /Cadrage.*cadrage\.md.*v2.*remplace v1/);
  assert.deepEqual(findAll("[data-test=card-mark] a").map((a) => a.getAttribute("href")), ["/cards/12/artifacts/framing/2?f=41"]);
});

test("555:C6 two files of a version are one encart and two links", async () => {
  const files = [{ id: 41, name: "a.md", pruned: false }, { id: 42, name: "b.md", pruned: false }];
  const { findAll } = await mount(TalkMarks, { marks: [mark({ files })], card });
  assert.equal(findAll("[data-test=card-mark]").length, 1);
  assert.deepEqual(findAll("[data-test=card-mark] a").map((a) => [a.textContent?.trim(), a.getAttribute("href")]), [["a.md", "/cards/12/artifacts/framing/2?f=41"], ["b.md", "/cards/12/artifacts/framing/2?f=42"]]);
});

test("555:C6 a pruned file says so and has no link; a replaced mark says by which version and leads to it", async () => {
  const pruned = await mount(TalkMarks, { marks: [mark({ files: [{ id: 41, name: "a.md", pruned: true }] })], card });
  assert.equal(pruned.findAll("[data-test=card-mark] a").length, 0);
  assert.match(pruned.find("[data-test=card-mark]")?.textContent ?? "", /a\.md.*élagué/);
  const replaced = await mount(TalkMarks, { marks: [mark({ version: 1, latest: 3, state: "replaced" })], card });
  assert.match(replaced.find("[data-test=card-mark]")?.textContent ?? "", /remplacée par v3/);
  assert.ok(replaced.findAll("[data-test=card-mark] a").some((a) => a.getAttribute("href") === "/cards/12/artifacts/framing/3"));
});

test("marks of a form with no page open the tab of their type", async () => {
  const { findAll } = await mount(TalkMarks, { marks: [mark({ form: "link", type: "pr", label: "PR", files: [{ id: 5, name: "PR 12", pruned: false }] })], card });
  assert.deepEqual(findAll("[data-test=card-mark] a").map((a) => a.getAttribute("href")), ["/cards/12?vue=pr"]);
});

test("nothing is drawn without marks", async () => {
  const { find } = await mount(TalkMarks, { marks: [], card });
  assert.equal(find("[data-test=card-mark]"), null);
});

const cite = (more: Partial<CardTalkMark> = {}) => mark({ kind: "cite", where: "reply", files: [], actor: "", actor_name: "", ...more });

test("555:C4 a citation has no « a déposé » line, says its type and version, and opens that version", async () => {
  const { find, findAll } = await mount(TalkMarks, { marks: [cite({ version: 2, latest: 2 })], card });
  assert.equal(find("[data-test=card-mark-line]"), null);
  const enc = find("[data-test=card-mark]")!;
  assert.equal(enc.getAttribute("data-kind"), "cite");
  assert.match(enc.textContent ?? "", /Cadrage.*cité.*v2/);
  assert.equal((enc.textContent ?? "").match(/Cadrage/g)?.length, 1);
  assert.deepEqual(findAll("[data-test=card-mark] a").map((a) => a.getAttribute("href")), ["/cards/12/artifacts/framing/2"]);
});

test("555:C6 an absent citation says nothing is deposited yet and has no link to a version; a missing one says so and leads to the latest", async () => {
  const absent = await mount(TalkMarks, { marks: [cite({ version: 0, latest: 0, state: "absent" })], card });
  assert.equal(absent.find("[data-test=card-mark]")?.getAttribute("data-state"), "absent");
  assert.match(absent.find("[data-test=card-mark]")?.textContent ?? "", /pas encore de dépôt/);
  assert.ok(!absent.findAll("[data-test=card-mark] a").some((a) => /artifacts/.test(a.getAttribute("href") ?? "")));
  const missing = await mount(TalkMarks, { marks: [cite({ version: 7, latest: 2, state: "missing" })], card });
  assert.match(missing.find("[data-test=card-mark]")?.textContent ?? "", /version introuvable/);
  assert.deepEqual(missing.findAll("[data-test=card-mark] a").map((a) => a.getAttribute("href")), ["/cards/12/artifacts/framing/2"]);
});
