import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { homeGroups } from "../../utils/home.ts";
import Awaiting from "./Awaiting.vue";

const NOW = Date.parse("2026-11-17T12:00:00Z");
const wait = (id: number, board: string, since: string, o: { word?: string; late?: boolean } = {}) =>
  ({ card: { id, board, title: `Carte ${id}` }, word: o.word ?? "awaits", since, late: o.late ?? false }) as never;
const boards = [{ id: "debussy", name: "Debussy", color: "violet", icon: "rocket" }, { id: "site", name: "Site", color: "blue", icon: "globe" }];
const groups = homeGroups([wait(1, "site", "2026-11-17T10:00:00Z", { word: "asks" }), wait(2, "debussy", "2026-11-16T12:00:00Z", { late: true }), wait(3, "debussy", "2026-11-17T09:00:00Z")], boards);
const facts = { act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], ledger: 0, reads: 0 };
const behind = { ...facts, kind: "behind", tone: "warn", by: "tag", count: 1, latest: "0.2.0", running: "0.1.0", updatable: true, act: "update" };
const open = { ...facts, kind: "session_failed", tone: "bad", status: "failed", act: "open", session: "0b6a", session_name: "demo" };
const props = (o: Record<string, unknown> = {}) => ({ groups, items: [], cards: "ok", attention: "ok", now: NOW, ...o });

test("the cards are a group per board, headed by its name and how many wait, the oldest group first", async () => {
  const { find, findAll } = await mount(Awaiting, props());
  assert.deepEqual(findAll("article[data-test^=home-group-]").map((g) => g.getAttribute("data-test")), ["home-group-debussy", "home-group-site"]);
  assert.equal(find("[data-test=home-group-debussy] h2")!.textContent, "Debussy");
  assert.equal(find("[data-test=home-group-debussy] [data-test=home-group-count]")!.textContent, "2");
  assert.equal(find("[data-test=home-group-debussy]")!.getAttribute("data-tint"), "violet");
  assert.match(find("[data-test=home-group-debussy] [data-test=home-group-late]")!.textContent!, /1 en retard/);
});

test("a line leads to the card, says how long it waits and the gesture it asks", async () => {
  const { find } = await mount(Awaiting, props());
  const line = find("[data-test=home-card-2]")!;
  assert.equal(line.getAttribute("href"), "/cards/2");
  assert.equal(line.getAttribute("data-late"), "true");
  assert.match(line.textContent!, /#2 · depuis 1 j/);
  assert.match(line.querySelector("[data-test=home-card-gesture]")!.textContent!, /Trancher/);
  assert.match(find("[data-test=home-card-1] [data-test=home-card-gesture]")!.textContent!, /Répondre/);
});

test("what the instance says waits leads to the page that holds the gesture, or to the session it opens", async () => {
  const { find } = await mount(Awaiting, props({ items: [behind, open] }));
  assert.equal(find("[data-test=home-attention-behind]")!.getAttribute("href"), "/instance");
  assert.match(find("[data-test=home-attention-behind]")!.textContent!, /Debussy 0.2.0 est publié/);
  assert.equal(find("[data-test=home-attention-session_failed]")!.getAttribute("href"), "/observability/sessions/0b6a");
  assert.equal(find("[data-test=home-instance] button"), null, "no act with a stake is done from the Home");
});

test("a read of the cards that failed says so, keeps what was listed and never reads as nothing waiting", async () => {
  const { find } = await mount(Awaiting, props({ cards: "failed" }));
  assert.match(find("[data-test=home-cards-failed]")!.textContent!, /n'ont pas pu être lues/);
  assert.equal(find("[data-test=home-cards-failed]")!.getAttribute("role"), "alert");
  assert.ok(find("[data-test=home-group-debussy]"));
});

test("a read of the instance's attention that failed says so", async () => {
  const { find } = await mount(Awaiting, props({ groups: [], attention: "failed" }));
  assert.match(find("[data-test=home-attention-failed]")!.textContent!, /n'a pas pu être lu/);
  assert.equal(find("[data-test=home-cards-failed]"), null);
});

test("while a read is not done, the page says it reads, soberly", async () => {
  const { find } = await mount(Awaiting, props({ groups: [], cards: "loading" }));
  assert.match(find("[data-test=home-loading]")!.textContent!, /Lecture en cours/);
});

test("a card whose handler was stopped for a missing tool says why on its line, and asks to look", async () => {
  const stopped = { ...(wait(4, "debussy", "2026-11-17T08:00:00Z", { word: "failed" }) as object), why: "outils manquants : Bash" } as never;
  const { find } = await mount(Awaiting, props({ groups: homeGroups([stopped], boards) }));
  const line = find("[data-test=home-card-4]")!;
  assert.match(line.querySelector("[data-test=home-card-why]")!.textContent!, /outils manquants : Bash/);
  assert.match(line.querySelector("[data-test=home-card-gesture]")!.textContent!, /Voir pourquoi/);
  assert.equal(find("[data-test=home-group-debussy] [data-test=home-group-count]")!.textContent, "1");
});
