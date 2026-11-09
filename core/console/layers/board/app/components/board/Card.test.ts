import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardActivity, BoardPlaced } from "../../utils/boards.ts";
import Card from "./Card.vue";

const NOW = Date.parse("2026-11-09T12:00:00Z");
const quiet: BoardActivity = {
  word: "manual", since: "2026-11-09T11:48:00Z", late: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0,
  deposited: [{ id: "framing", label: "Le cadrage", count: 0 }, { id: "demo", label: "La démo", count: 0 }], progress: "", progress_at: "",
};
const FRAMING = { id: "framing", label: "Verdict de cadrage", on: ["framing"], by: "director", options: [{ id: "go", label: "Go", green: true, note: false }] };
/** A card on the board `self`, created at 09:00, doing what `activity` says (the rest as a quiet card's). */
const placed = (activity: Partial<BoardActivity> = {}, more: Partial<BoardPlaced> = {}): BoardPlaced => ({
  card: { id: 12, title: "Le tableau des sessions", state: "framing", state_at: "2026-11-09T11:48:00Z", board: "self", brief: "", requester: "director",
    requester_name: "director", created_at: "2026-11-09T09:00:00Z", updated_at: "", archived_at: null, type: "idea", issue: "", issue_url: "" },
  activity: { ...quiet, ...activity },
  moves: [{ state: "build", label: "Construction", refused: "il faut une décision verte" }, { state: "closed", label: "Fermée", refused: "" }],
  awaited: [],
  ...more,
});
const props = (p: BoardPlaced, more = {}) => ({ placed: p, state: "Cadrage", now: NOW, busy: false, folded: false, ...more });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
/** What an element's children say, one by one (icons say nothing). */
const parts = (el: Element | null) => [...(el?.children ?? [])].map((c) => text(c)).filter(Boolean);

test("a card that awaits the Director says it in its band, since when, late or not, and offers to decide on its page", async () => {
  const { find, findAll } = await mount(Card, props(placed({ word: "awaits", late: true, orchestrator: "id-12", orchestrator_name: "card-12", cost_usd: 0.38 }, { awaited: [FRAMING] })));
  assert.equal(find("[data-test=board-card]")!.getAttribute("data-activity"), "awaits");
  assert.equal(find("[data-test=board-card]")!.hasAttribute("data-late"), true);
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["À toi", "en retard", "depuis 12 min"]);
  const message = find("[data-test=board-card-message]")!;
  assert.deepEqual([message.getAttribute("data-kind"), text(message)], ["awaits", "attend : Verdict de cadrage"]);
  assert.equal(find("[data-test=board-decide]")!.getAttribute("href"), "/boards/self/cards/12");
  assert.equal(find("[data-test=board-relaunch]"), null);
  const cells = findAll(".board-card__cell");
  assert.deepEqual([cells.length, cells[0]!.getAttribute("data-test"), text(cells[1]!)], [2, "board-move", "Trancher"]);
});

test("a card whose orchestrator failed points to its session and offers to relaunch it; one without, to start it", async () => {
  const failed = await mount(Card, props(placed({ word: "failed", orchestrator: "id-12", orchestrator_name: "card-12" })));
  assert.equal(text(failed.find("[data-test=board-card-band] b")), "En échec");
  const session = failed.find("[data-test=board-card-message] a")!;
  assert.deepEqual([session.getAttribute("href"), text(session)], ["/sessions/id-12", "voir card-12"]);   // by its id, shown by its name
  const relaunch = failed.find("[data-test=board-relaunch]") as HTMLButtonElement;
  assert.equal(text(relaunch), "Relancer");
  relaunch.click();
  assert.deepEqual(failed.emitted.relaunch, [[12]]);
  const unstarted = await mount(Card, props(placed({ word: "unstarted" })));
  assert.equal(text(unstarted.find("[data-test=board-relaunch]")), "Démarrer");
  assert.match(text(unstarted.find("[data-test=board-card-message]"))!, /il n'a pas démarré/);
  const busy = await mount(Card, props(placed({ word: "failed" }), { busy: true }));
  assert.equal((busy.find("[data-test=board-relaunch]") as HTMLButtonElement).disabled, true);
});

test("a card at work says its last progress, and its skeleton its time, its cost and its sessions at work", async () => {
  const p = placed({ word: "running", orchestrator: "id-12", orchestrator_name: "card-12", active: 3, cost_usd: 1.24, progress: "Plan validé", progress_at: "2026-11-09T11:58:00Z" });
  const { find } = await mount(Card, props(p));
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["En cours", "depuis 12 min"]);
  const message = find("[data-test=board-card-message]")!;
  assert.deepEqual([message.getAttribute("data-kind"), text(message)], ["progress", "Plan validé avancement · il y a 2 min"]);
  assert.deepEqual(parts(find("[data-test=board-card-skeleton]")), ["n° 12", "3 h", "$1.24", "3"]);
  assert.equal(text(find(".board-card__cell")), "Ouvrir");
});

test("a card without sessions shows « — », never « $0.00 », and a stray shows the state no column names", async () => {
  const { find } = await mount(Card, props(placed(), { stray: true, state: "gone" }));
  assert.deepEqual(parts(find("[data-test=board-card-skeleton]")), ["n° 12", "gone", "3 h", "—", "—"]);
  assert.equal(find("[data-test=board-card-message]"), null);   // a quiet card on a board without orchestrator says nothing
  assert.equal(text(find("[data-test=board-card-band] b")), "À la main");
});

test("a card that is done shows its state's label, when it was done, and the time it took", async () => {
  const p = placed({ word: "done", since: "2026-11-09T11:00:00Z" });
  const { find } = await mount(Card, props(p, { state: "Livrée" }));
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["Livrée", "il y a 1 h"]);
  assert.equal(parts(find("[data-test=board-card-skeleton]"))[1], "2 h");   // from 09:00 to its end at 11:00, not until now
});

test("a card shows its type's artifacts, deposited or not, and how many", async () => {
  const { findAll } = await mount(Card, props(placed({ deposited: [{ id: "framing", label: "Le cadrage", count: 0 }, { id: "demo", label: "La démo", count: 3 }] })));
  const chips = findAll("[data-test=board-card-deposits] .board-card__deposit");
  assert.deepEqual(chips.map(text), ["Le cadrage —", "La démo · 3"]);
  assert.deepEqual(chips.map((c) => c.hasAttribute("data-none")), [true, false]);
});

test("picking a state in the menu asks to move the card there", async () => {
  const { find, emitted } = await mount(Card, props(placed()));
  const menu = find("[data-test=board-move]") as HTMLSelectElement;
  menu.value = "closed";
  menu.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.move, [[12, "closed"]]);
  assert.equal(menu.value, "");
});

test("folded, a card is one line: its title and its signals; it unfolds, and folds back, on its button", async () => {
  const folded = await mount(Card, props(placed({ word: "awaits", orchestrator: "id-12", orchestrator_name: "card-12", cost_usd: 0.38 }), { folded: true }));
  assert.equal(folded.find("[data-test=board-card]")!.hasAttribute("data-folded"), true);
  assert.equal(text(folded.find(".board-card__title")), "Le tableau des sessions");
  assert.equal(folded.find(".board-card__pip")!.getAttribute("aria-label"), "À toi");
  assert.equal(text(folded.find("[data-test=board-card-signals]")), "$0.38");
  assert.equal(folded.find(".board-card__foot"), null);
  (folded.find("[aria-expanded=false]") as HTMLButtonElement).click();
  assert.deepEqual(folded.emitted.fold, [[12]]);
  const open = await mount(Card, props(placed()));
  (open.find("[aria-expanded=true]") as HTMLButtonElement).click();
  assert.deepEqual(open.emitted.fold, [[12]]);
});
