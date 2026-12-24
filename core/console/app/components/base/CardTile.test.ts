import { test, type TestContext } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { PlacedActivity, PlacedCard, TileAgent } from "../../utils/tile.ts";
import { createSSRApp, h, nextTick, ref } from "vue";
import { renderToString } from "vue/server-renderer";
import { QUOTA_RESET, TILE_DRAWN_AT, TILE_FOLLOW, TILE_STEADY, tileMiss } from "../../utils/tile.ts";
import CardTile from "./CardTile.vue";
import { i18n, inLanguage, tongueOf } from "../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const NOW = Date.parse("2026-11-09T12:00:00Z");
const quiet: PlacedActivity = {
  word: "manual", since: "2026-11-09T11:48:00Z", late: false, late_by: null, stalled: false, handler: "", handler_name: "", handler_agent: "", active: 0, at_work: [], participants: [], cost_usd: 0,
  deposited: [], jobs: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "", waits_for: "", waits_on: [], waits_at: "", kept_by: "", failure: "", quota_cut_at: "", missed: [],
};
const FRAMING = { id: "framing", label: "Verdict de cadrage", on: ["framing"], by: "director", options: [{ id: "go", label: "Go", green: true, note: false, closes: false }] };
const placed = (activity: Partial<PlacedActivity> = {}, more: Partial<PlacedCard> = {}): PlacedCard => ({
  card: { tuning: null, pull: "", pull_url: "", id: 12, title: "Le tableau des sessions", learns: "", theme: "", lot: "", learns_name: "", asked_from: "", asked_from_name: "", state: "framing", state_at: "2026-11-09T11:48:00Z", board: "self", board_name: "Soi", requester: "director",
    director_name: "", state_label: "", type_label: "", director: "", requester_name: "director", created_at: "2026-11-09T09:00:00Z", updated_at: "", archived_at: null, type: "idea", issue: "", issue_url: "", routine: "", picked_by: 0, parent: 0 },
  activity: { ...quiet, ...activity },
  awaited: [],
  held: [],
  waiting: [],
  answered: [],
  outcome: "",
  out: [],
  follows: [],
  blockers: [],
  unblocks: [],
  arrived: 0,
  title_provisional: false, for_reader: true,
  ...more,
});
const props = (p: PlacedCard, more = {}) => ({
  placed: p, state: "Cadrage", clock: () => NOW, busy: false, folded: false, to: `/boards/${p.card.board}/cards/${p.card.id}`, sessionTo: (id: string) => `/sessions/${id}`, ...more,
});
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
const parts = (el: Element | null) => [...(el?.children ?? [])].map((c) => text(c)).filter(Boolean);

const waitOn = (verb: PlacedCard["activity"]["waits_on"][number]["verb"], more: Partial<PlacedCard["activity"]["waits_on"][number]> = {}) => ({ verb, label: "", n: 0, place: 0, why: "" as const, verdict: "", agent: "", agent_name: "", session: "", ...more });

test("a card that waits for another Director is neutral: their name, no pip, nothing late, and it opens instead of being decided", async () => {
  const p = placed({ word: "awaits", late: true, late_by: 1, since: "2026-11-09T09:00:00Z" });
  const theirs = { ...p, for_reader: false, card: { ...p.card, director: "theo", director_name: "Théo Marchand" } };
  const open = await mount(CardTile, props(theirs));
  const tile = open.find("[data-test=board-card]")!;
  assert.deepEqual([tile.getAttribute("data-activity"), tile.getAttribute("data-late")], ["theirs", null]);
  assert.match(text(open.find("[data-test=board-card-band]"))!, /^Attend Théo Marchand/);
  assert.deepEqual([open.find(".cardtile__late"), open.find("[data-test=board-decide]")], [null, null]);
  assert.equal(text(open.find(".cardtile__foot")), "Ouvrir");
  const folded = await mount(CardTile, props(theirs, { folded: true }));
  assert.equal(folded.find(".cardtile__pip"), null);
  const asks = { ...theirs, activity: { ...theirs.activity, word: "asks" as const } };
  assert.equal(text((await mount(CardTile, props(asks))).find(".cardtile__foot")), "Ouvrir");
  const own = await mount(CardTile, props(p));
  assert.equal(own.find("[data-test=board-card]")!.getAttribute("data-late"), "warn");
  assert.notEqual(own.find("[data-test=board-decide]"), null);
});

test("the report of a delegation is a link to its session, under its agent's name, its mission in the title", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "running", waits_for: "delegation", waits_on: [waitOn("report", { agent: "zax93m", agent_name: "Vivaldi", session: "s-9", label: "Icônes Lucide" })] })));
  assert.equal(text(find("[data-test=board-card-message]")), "Attend le rapport de Vivaldi");
  const link = find("[data-test=board-card-report]")!;
  assert.deepEqual([link.getAttribute("href"), link.getAttribute("title"), text(link)], ["/sessions/s-9", "Icônes Lucide", "Vivaldi"]);
});

test("a card that asks says it in its band, as it is the Director's turn, and offers to answer on its page", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "asks", handler: "id-12", handler_name: "card-12" })));
  assert.equal(find("[data-test=board-card]")!.getAttribute("data-activity"), "asks");
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["Réponse attendue", "vous attend depuis 12 min"]);
  assert.equal(find("[data-test=board-card-message]")!.getAttribute("data-kind"), "asks");
  assert.equal(find("[data-test=board-answer]")!.getAttribute("href"), "/boards/self/cards/12");
  assert.equal(text(find("[data-test=board-answer]")), "Répondre");
  assert.equal(find("[data-test=board-decide]"), null);
  assert.equal(find("[data-test=board-relaunch]"), null);
});

test("a card that awaits the Director says it in its band, since when, late or not, and offers to decide it on the board", async () => {
  const { find, findAll } = await mount(CardTile, props(placed({ word: "awaits", late: true, late_by: 1, stalled: false, handler: "id-12", handler_name: "card-12", cost_usd: 0.38 }, { awaited: [FRAMING] })));
  assert.equal(find("[data-test=board-card]")!.getAttribute("data-activity"), "awaits");
  assert.equal(find("[data-test=board-card]")!.hasAttribute("data-late"), true);
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["Verdict attendu", "en retard", "vous attend depuis 12 min"]);
  const message = find("[data-test=board-card-message]")!;
  assert.deepEqual([message.getAttribute("data-kind"), text(message)], ["awaits", "attend : Verdict de cadrage"]);
  assert.equal(find("[data-test=board-decide]")!.getAttribute("href"), null);
  assert.equal(find("[data-test=board-relaunch]"), null);
  const cells = findAll(".cardtile__cell");
  assert.deepEqual([cells.length, text(cells[0]!)], [1, "Trancher"]);
});

test("a card stalled says so in its band: the brick computed it, the tile only draws it", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "idle", stalled: true, handler: "id-12", handler_name: "card-12" })));
  assert.equal(find("[data-test=board-card]")!.hasAttribute("data-stalled"), true);
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["À l'arrêt", "sans un mot", "depuis 12 min"]);
  const calm = await mount(CardTile, props(placed({ word: "idle", handler: "id-12", handler_name: "card-12" })));
  assert.equal(calm.find("[data-test=board-card]")!.hasAttribute("data-stalled"), false);
  assert.deepEqual(parts(calm.find("[data-test=board-card-band]")), ["À l'arrêt", "depuis 12 min"]);
  assert.match(find("[data-test=board-card-stalled]")!.getAttribute("title")!, /^Son handler s'est arrêté sans un mot depuis plus longtemps/);
  const folded = await mount(CardTile, props(placed({ word: "idle", stalled: true, handler: "id-12", handler_name: "card-12" }), { folded: true }));
  assert.equal(text(folded.find("[data-test=board-card-signals] [data-test=board-card-stalled]")), "sans un mot");
});

test("the stalled badge says who was told and which try, or that nobody was yet", async () => {
  const stalled = placed({ word: "idle", stalled: true, handler: "id-12", handler_name: "card-12" });
  const told = await mount(CardTile, props(stalled, { watch: { keeper: "task-debussy-1", told_at: "2026-11-09T14:52:10Z", n: 1, tries: 2 } }));
  assert.match(told.find("[data-test=board-card-stalled]")!.getAttribute("title")!, /Signalée à task-debussy-1 à 14:52, essai 1\/2$/);
  const folded = await mount(CardTile, props(stalled, { folded: true, watch: { keeper: "task-debussy-1", told_at: "2026-11-09T14:52:10Z", n: 2, tries: 2 } }));
  assert.match(folded.find("[data-test=board-card-stalled]")!.getAttribute("title")!, /Signalée à task-debussy-1 à 14:52, essai 2\/2$/);
  const kept = await mount(CardTile, props(stalled, { watch: { keeper: "task-debussy-1", told_at: "", n: 0, tries: 2 } }));
  assert.match(kept.find("[data-test=board-card-stalled]")!.getAttribute("title")!, /Pas encore signalée$/);
  const none = await mount(CardTile, props(stalled));
  assert.match(none.find("[data-test=board-card-stalled]")!.getAttribute("title")!, /Pas encore signalée$/);
});

test("a card that awaits only a line waiting for the Director's answer shows that question, with its author, in place of the message and of the link", async () => {
  const line = { id: 14, kind: "question", label: "Question au Directeur", by: "director", actor: "session-1", actor_name: "Schubert", agent: "", has_face: false, at: "2026-11-09T11:50:00Z", text: "Une page ou deux ?", answerable: [{ id: "answer", label: "Réponse", by: "director", answers: "question" }] };
  const { find } = await mount(CardTile, props(placed({ word: "asks" }, { waiting: [line] })));
  assert.equal(text(find("[data-test=question-text]")), "Une page ou deux ?");
  assert.match(text(find("[data-test=question-who]"))!, /Schubert/);
  assert.ok(!find("[data-test=board-card-message]"));
  assert.equal(text(find("[data-test=board-card-band] b")), "Réponse attendue");
  assert.equal(find("[data-test=board-answer]"), null, "the reply is made in place");
});

test("an idle card that owes a deposit says what its handler must deposit, and still offers to relaunch", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "idle", handler: "id-12", handler_name: "card-12", waits_for: "handler", waits_on: [waitOn("redeposit", { label: "Le cadrage", why: "answers" })] })));
  const message = find("[data-test=board-card-message]")!;
  assert.deepEqual([message.getAttribute("data-kind"), text(message)], ["quiet", "Son handler doit redéposer « Le cadrage », antérieur aux réponses"]);
  assert.equal(text(find("[data-test=board-relaunch]")), "Relancer");
});

test("a card whose handler failed points to its session and offers to relaunch it; one without, to start it", async () => {
  const failed = await mount(CardTile, props(placed({ word: "failed", handler: "id-12", handler_name: "card-12" })));
  assert.equal(text(failed.find("[data-test=board-card-band] b")), "En échec");
  const session = failed.find("[data-test=board-card-message] a")!;
  assert.deepEqual([session.getAttribute("href"), text(session)], ["/sessions/id-12", "voir card-12"]);
  const relaunch = failed.find("[data-test=board-relaunch]") as HTMLButtonElement;
  assert.equal(text(relaunch), "Relancer");
  relaunch.click();
  assert.deepEqual(failed.emitted.relaunch, [[12]]);
  const unstarted = await mount(CardTile, props(placed({ word: "unstarted" })));
  assert.equal(text(unstarted.find("[data-test=board-relaunch]")), "Démarrer");
  assert.match(text(unstarted.find("[data-test=board-card-message]"))!, /il n'a pas démarré/);
  const aside = await mount(CardTile, props(placed({ word: "paused", paused_since: "2026-11-09T11:00:00Z", paused_reason: "plus tard" })));
  assert.equal(aside.find("[data-activity=paused]") !== null, true);
  assert.match(text(aside.find("[data-test=board-card-message]"))!, /Gelée : plus tard/);
  assert.equal(aside.find("[data-test=board-relaunch]"), null, "nothing to start or relaunch: it is put aside");
  const busy = await mount(CardTile, props(placed({ word: "failed" }), { busy: true }));
  assert.equal((busy.find("[data-test=board-relaunch]") as HTMLButtonElement).disabled, true);
});

test("a card at work says its last progress, and its skeleton its time, its cost and its sessions at work", async () => {
  const p = placed({ word: "running", handler: "id-12", handler_name: "card-12", active: 3, cost_usd: 1.24, progress: "Plan validé", progress_at: "2026-11-09T11:58:00Z" });
  const { find } = await mount(CardTile, props(p));
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["En cours", "depuis 12 min"]);
  const message = find("[data-test=board-card-message]")!;
  assert.deepEqual([message.getAttribute("data-kind"), text(message)], ["progress", "Plan validé avancement · il y a 2 min"]);
  assert.deepEqual(parts(find("[data-test=board-card-skeleton]")), ["n° 12", "âge 3 h", "1,24 $US", "3"]);
  assert.equal(text(find(".cardtile__cell")), "Ouvrir");
});

test("a card without sessions shows « — », never « $0.00 », and a stray shows the state no column names", async () => {
  const { find } = await mount(CardTile, props(placed(), { stray: true, state: "gone" }));
  assert.deepEqual(parts(find("[data-test=board-card-skeleton]")), ["n° 12", "gone", "âge 3 h", "—", "—"]);
  assert.ok(!find("[data-test=board-card-message]"));
  assert.equal(text(find("[data-test=board-card-band] b")), "À la main");
});

test("a card that is done shows its state's label, when it was done, and the time it took", async () => {
  const p = placed({ word: "done", since: "2026-11-09T11:00:00Z" });
  const { find } = await mount(CardTile, props(p, { state: "Livrée" }));
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["Livrée", "il y a 1 h"]);
  assert.equal(parts(find("[data-test=board-card-skeleton]"))[1], "a duré 2 h");
});

test("a card shows what was deposited, with how many files, even one, and nothing else", async () => {
  const { findAll } = await mount(CardTile, props(placed({ deposited: [{ id: "framing", label: "Le cadrage", count: 1, asked: "" }, { id: "demo", label: "La démo", count: 3, asked: "" }] })));
  const chips = findAll("[data-test=board-card-deposits] .cardtile__deposit");
  assert.deepEqual(chips.map(text), ["Le cadrage · 1", "La démo · 3"]);
  assert.equal(chips.some((c) => c.hasAttribute("data-asked")), false);
  const one = await mount(CardTile, props(placed({ deposited: [{ id: "framing", label: "Le cadrage", count: 1, asked: "" }] })));
  assert.deepEqual(one.findAll(".cardtile__deposit").map(text), ["Le cadrage · 1"]);
  assert.equal(one.find("[data-none]"), null);
});

test("a card with nothing deposited and nothing asked has no row of pills, and says nothing in its place", async () => {
  const { find } = await mount(CardTile, props(placed()));
  assert.ok(!find("[data-test=board-card-deposits]"));
  assert.equal(find("[data-none]"), null);
  assert.doesNotMatch(text(find("[data-test=board-card]")) ?? "", /aucun dépôt/);
});

test("folded, a card is one line: its title and its signals; it unfolds, and folds back, on its button", async () => {
  const folded = await mount(CardTile, props(placed({ word: "awaits", handler: "id-12", handler_name: "card-12", cost_usd: 0.38 }), { folded: true }));
  assert.equal(folded.find("[data-test=board-card]")!.hasAttribute("data-folded"), true);
  assert.equal(text(folded.find(".cardtile__title")), "Le tableau des sessions");
  assert.equal(folded.find(".cardtile__pip")!.getAttribute("aria-label"), "Verdict attendu");
  assert.equal(text(folded.find("[data-test=board-card-signals]")), "0,38 $US");
  assert.equal(folded.find(".cardtile__foot"), null);
  (folded.find("[aria-expanded=false]") as HTMLButtonElement).click();
  assert.deepEqual(folded.emitted.fold, [[12]]);
  const open = await mount(CardTile, props(placed()));
  (open.find("[aria-expanded=true]") as HTMLButtonElement).click();
  assert.deepEqual(open.emitted.fold, [[12]]);
});

test("its links are the page's to name: every link to the card goes where `to` says, the failed card's session where `sessionTo` says", async () => {
  const named = { to: "/elsewhere/cards/12", sessionTo: (id: string) => `/elsewhere/${id}` };
  const failed = placed({ word: "failed", handler: "id-12", handler_name: "card-12" });
  const { find } = await mount(CardTile, props(failed, named));
  assert.equal(find(".cardtile__title")!.getAttribute("href"), "/elsewhere/cards/12");
  assert.equal(find("[data-test=board-card-message] a")!.getAttribute("href"), "/elsewhere/id-12");
  const folded = await mount(CardTile, props(failed, { ...named, folded: true }));
  assert.equal(folded.find(".cardtile__title")!.getAttribute("href"), "/elsewhere/cards/12");
  const open = await mount(CardTile, props(placed({ word: "running" }), named));
  assert.deepEqual([text(open.find(".cardtile__cell")), open.find(".cardtile__cell")!.getAttribute("href")], ["Ouvrir", "/elsewhere/cards/12"]);
  const decide = await mount(CardTile, props(placed({ word: "awaits" }), named));
  assert.equal(text(decide.find("[data-test=board-decide]")), "Trancher");
  assert.equal(decide.find(".cardtile__title")!.getAttribute("href"), "/elsewhere/cards/12");
});

test("« Trancher » asks the page to open the card's verdict: it emits the card, and leads nowhere itself", async () => {
  const { find, emitted } = await mount(CardTile, props(placed({ word: "awaits" }, { awaited: [FRAMING] })));
  find("[data-test=board-decide]")!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.decide, [[12]]);
});

test("a card stalled and told says who keeps it, a button that emits the card and the keeper; one not told keeps today's mark", async () => {
  const kept = placed({ word: "idle", stalled: true, kept_by: "task-self-1", handler: "id-12", handler_name: "card-12" });
  for (const folded of [false, true]) {
    const { find, emitted } = await mount(CardTile, props(kept, { folded }));
    const keeper = find("[data-test=board-card-keeper]") as HTMLButtonElement;
    assert.equal(keeper.tagName, "BUTTON");
    assert.match(text(keeper)!, /gardée par task-self-1/);
    assert.equal(find("[data-test=board-card-stalled]"), null);
    keeper.click();
    assert.deepEqual(emitted.keeper, [[12, "task-self-1"]]);
  }
  const unsaid = await mount(CardTile, props(placed({ word: "idle", stalled: true, handler: "id-12", handler_name: "card-12" })));
  assert.equal(unsaid.find("[data-test=board-card-keeper]"), null);
  assert.equal(text(unsaid.find("[data-test=board-card-stalled]")), "sans un mot");
  const calm = await mount(CardTile, props(placed({ word: "idle", stalled: true, kept_by: "" })));
  assert.equal(calm.find("[data-test=board-card-keeper]") === null, true);
});

test("a card handed to its stage steward offers its panel in its message, or as a flag once folded, never in the band; a card with no keeper offers none", async () => {
  const handed = placed({ word: "handed", kept_by: "stage-self-landing", waits_for: "stage" });
  const open = await mount(CardTile, props(handed));
  const link = open.find("[data-test=board-card-keeper]") as HTMLButtonElement;
  assert.equal(link.tagName, "BUTTON");
  assert.equal(link.closest("[data-test=board-card-message]") !== null, true);
  assert.equal(link.closest("[data-test=board-card-band]"), null);
  assert.equal(text(link), "ouvrir sa veille");
  assert.equal(link.getAttribute("title"), "Ouvrir le panneau de son stage steward.");
  assert.equal(text(open.find("[data-test=board-card-band]")!.querySelector("b")), "En charge");
  assert.equal(open.find("[data-test=board-card-stalled]"), null);
  link.click();
  assert.deepEqual(open.emitted.keeper, [[12, "stage-self-landing"]]);
  const folded = await mount(CardTile, props(handed, { folded: true }));
  const flag = folded.find("[data-test=board-card-keeper]") as HTMLButtonElement;
  assert.equal(flag.getAttribute("aria-label"), "Ouvrir la veille de la carte 12");
  assert.equal(flag.textContent!.trim(), "");
  flag.click();
  assert.deepEqual(folded.emitted.keeper, [[12, "stage-self-landing"]]);
  for (const folded of [false, true]) assert.equal((await mount(CardTile, props(placed({ word: "handed" }), { folded }))).find("[data-test=board-card-keeper]"), null);
  const stopped = await mount(CardTile, props(placed({ word: "idle", stalled: true, kept_by: "task-self-1" })));
  assert.equal(stopped.find("[data-test=board-card-band] [data-test=board-card-keeper]")!.classList.contains("cardtile__stalled"), true);
  assert.match(stopped.find("[data-test=board-card-keeper]")!.getAttribute("title")!, /^Arrêtée, dite à task-self-1/);
});

const SPLIT = (more = {}) => ({
  parent: 12, title: "Le tableau des sessions", done: 1, total: 3, waiting: 0, columns: ["a"], ...more,
  cards: [{ id: 13, title: "a", state: "", column: "", outcome: "success", word: "done" }, { id: 14, title: "b", state: "", column: "", outcome: "", word: "running" }, { id: 15, title: "c", state: "", column: "", outcome: "", word: "running" }],
});

test("a parent card is a compact meta tile at home: her title, her sub-cards' bar and what ended, no activity of her own", async () => {
  const { find } = await mount(CardTile, props(placed(), { meta: SPLIT() }));
  const tile = find("[data-test=board-card]")!;
  assert.equal(tile.hasAttribute("data-meta"), true);
  assert.equal(text(find("[data-test=board-card-band]")), "Carte mère");
  assert.equal(find(".cardtile__title")!.getAttribute("href"), "/boards/self/cards/12");
  assert.equal(find("[data-test=split-bar]")!.querySelectorAll("[data-test=split-box]").length, 3);
  assert.equal(text(find("[data-test=split-count]")), "1/3");
  assert.equal(find("[data-test=split-count]")!.getAttribute("aria-label"), "1 terminée sur 3");
  assert.equal(find("[data-test=split-count]")!.getAttribute("title"), "1 terminée sur 3");
  assert.ok(!find("[data-test=board-card-message]"));
  assert.ok(!find("[data-test=board-card-deposits]"));
  assert.equal(find(".cardtile__foot") === null, true);
});

test("a meta tile says how many sub-cards wait for the Director", async () => {
  const { find, set } = await mount(CardTile, props(placed(), { meta: SPLIT() }));
  assert.equal(find("[data-test=split-waiting]"), null);
  await set({ meta: SPLIT({ waiting: 2 }) });
  assert.equal(text(find("[data-test=split-waiting]")), "2 vous attendent");
});

test("a tile with no meta is drawn as before", async () => {
  const { find } = await mount(CardTile, props(placed()));
  assert.equal(find("[data-test=board-card]")!.hasAttribute("data-meta"), false);
  assert.equal(find("[data-test=split-bar]"), null);
});

test("a tile may name its state, for a halo that holds several of a column's states", async () => {
  const { find, set } = await mount(CardTile, props(placed(), { state: "Cadrage" }));
  assert.equal(find("[data-test=board-card-state]"), null);
  await set({ labelled: true });
  assert.equal(text(find("[data-test=board-card-state]")), "Cadrage");
});

const JOB = { id: 12, command: "debussy test --detach", running: false, place: 1, requested_at: "2026-11-09T11:57:00Z", started_at: "", long_at: "2026-11-09T12:17:00Z" };
const GOING = { ...JOB, running: true, place: 0, started_at: "2026-11-09T11:58:00Z" };

test("a card whose job is in line says « En file », and its job's mark says how long, and opens the job in the queue", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "queued", handler: "id-12", handler_name: "card-12", waits_for: "job", waits_on: [waitOn("job", { n: 12, label: "debussy test --detach", place: 1 })], jobs: [JOB] })));
  assert.deepEqual(parts(find("[data-test=board-card-band]")).slice(0, 1), ["En file"]);
  const mark = find("[data-test=board-card-job]")!;
  assert.deepEqual(parts(mark), ["Job 12", "en file 3 min"]);
  assert.equal(mark.querySelector("a")!.getAttribute("href"), "/observability/queue?job=12");
  assert.ok(!find("[data-test=board-card-message]"));
  assert.equal(text(find(".cardtile__cell")), "Ouvrir");
  assert.equal(find("[data-test=board-relaunch]"), null);
});

test("the mark is drawn while the handler runs, with the two durations of a job that went, never their sum", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "running", active: 1, handler: "id-12", handler_name: "card-12", jobs: [GOING] })));
  assert.equal(find("[data-test=board-card]")!.getAttribute("data-activity"), "running");
  assert.deepEqual(parts(find("[data-test=board-card-job]")), ["Job 12", "1 min en file · en cours 2 min"]);
  assert.equal(find("[data-test=board-card-job] a")!.getAttribute("href"), "/observability/queue?job=12");
});

test("with several jobs the mark says the first and counts the others", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "running", active: 1, jobs: [GOING, { ...JOB, id: 13 }, { ...JOB, id: 14, place: 2 }] })));
  assert.deepEqual(parts(find("[data-test=board-card-job]")), ["Job 12", "+2", "1 min en file · en cours 2 min"]);
});

test("the wait in line turns warn once it is long, and says so with data-long", async () => {
  const wait = { ...JOB, requested_at: "2026-11-09T11:35:00Z", long_at: "2026-11-09T11:55:00Z" };
  const { find } = await mount(CardTile, props(placed({ word: "queued", jobs: [wait] })));
  assert.equal(find("[data-test=board-card-job]")!.hasAttribute("data-long"), true);
  const calm = await mount(CardTile, props(placed({ word: "queued", jobs: [JOB] })));
  assert.equal(calm.find("[data-test=board-card-job]")!.hasAttribute("data-long"), false);
});

test("folded, a card with a job shows a pip with the length of the phase it is in, and says the rest in its title", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "running", active: 1, jobs: [GOING] }), { folded: true }));
  const pip = find(".cardtile__jobpip")!;
  assert.equal(text(pip), "2 min");
  assert.equal(pip.getAttribute("title"), "Job 12 : 1 min en file · en cours 2 min");
  assert.equal(pip.getAttribute("aria-label"), "Job 12 : 1 min en file · en cours 2 min");
  const waiting = await mount(CardTile, props(placed({ word: "queued", jobs: [JOB] }), { folded: true }));
  assert.equal(text(waiting.find(".cardtile__jobpip")), "3 min");
});

test("a card with no job has no mark, folded or not", async () => {
  assert.equal((await mount(CardTile, props(placed({ word: "running", active: 1 })))).find("[data-test=board-card-job]"), null);
  assert.equal((await mount(CardTile, props(placed({ word: "running", active: 1 }), { folded: true }))).find(".cardtile__jobpip"), null);
});

test("an idle card that owes a deposit says what its handler must deposit, and still offers to relaunch", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "idle", handler: "id-12", handler_name: "card-12", waits_for: "handler", waits_on: [waitOn("redeposit", { label: "Le cadrage", why: "answers" })] })));
  assert.equal(text(find("[data-test=board-card-message]")), "Son handler doit redéposer « Le cadrage », antérieur aux réponses");
  assert.equal(text(find("[data-test=board-relaunch]")), "Relancer");
});

test("folded, a card running only a job shows its LED without a « 0 »", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "running", active: 0, waits_for: "job", waits_on: [waitOn("job", { n: 415, label: "x" })] }), { folded: true }));
  assert.equal(text(find(".cardtile__live")), "");
  assert.notEqual(find(".cardtile__led"), null);
});

const RAVEL: TileAgent = { id: "ravel", name: "Ravel", has_face: false, state: "au travail", presence: "working" };
const member = (id: string, name: string): TileAgent => ({ id, name, has_face: false, state: "au travail", presence: "working" });
const VERDI = member("verdi", "Verdi");
const BACH = member("bach", "Bach");
const OUTSIDER: TileAgent = { id: "zz", name: "Zoé", has_face: false, state: "", to: "/sessions/s-zz" };
const faces = (handler: TileAgent | null, others: TileAgent[] = [], more: TileAgent[] = []) => ({ faces: { handler, others, more } });
const RUNNING = { word: "running" as const, handler: "id-12", handler_name: "card-12", handler_agent: "ravel", active: 1 };

test("a card with an agent at its handler shows it: face, name and state, in place of the sessions count, and a click opens it", async () => {
  const { find, emitted } = await mount(CardTile, props(placed(RUNNING), faces(RAVEL)));
  const who = find("[data-test=board-card-agent]")!;
  assert.equal(text(who.querySelector("b")), "Ravel");
  assert.equal(text(who.querySelector("span:not(.persona__face)")), "au travail");
  assert.equal(who.getAttribute("data-presence"), "working");
  assert.equal(who.getAttribute("aria-label"), "Parler à Ravel (au travail)");
  assert.equal(who.querySelector(".persona__initial")!.textContent, "R");
  assert.equal(find("[title='Ses sessions au travail']"), null);
  (who as HTMLButtonElement).click();
  assert.deepEqual(emitted.agent, [["ravel"]]);
});

test("a handler and two delegations at work show three faces, the handler first; a click on a delegated face opens that agent", async () => {
  const { findAll, find, emitted } = await mount(CardTile, props(placed({ ...RUNNING, active: 3 }), faces(RAVEL, [VERDI, BACH])));
  assert.equal(find("[role=group]")!.getAttribute("aria-label"), "Intervenants de la carte");
  const all = findAll("[data-test=board-card-face], [data-test=board-card-agent]");
  assert.deepEqual(all.map((x) => x.getAttribute("data-test")), ["board-card-agent", "board-card-face", "board-card-face"]);
  assert.equal(findAll("[data-test=board-card-face]").length, 2);
  const second = findAll("[data-test=board-card-face]")[0]!;
  assert.equal(second.getAttribute("aria-label"), "Parler à Verdi (au travail)");
  assert.equal(second.getAttribute("title"), "Verdi");
  (second as HTMLButtonElement).click();
  assert.deepEqual(emitted.agent, [["verdi"]]);
});

test("beyond three faces, +N names the others on hover and lists them in a popover", async () => {
  const { find, findAll, emitted } = await mount(CardTile, props(placed({ ...RUNNING, active: 5 }), faces(RAVEL, [VERDI, BACH], [member("liszt", "Liszt"), member("satie", "Satie")])));
  const more = find("[data-test=board-card-more]")!;
  assert.equal(text(more), "+2");
  assert.equal(more.getAttribute("title"), "Aussi à l'œuvre : Liszt, Satie");
  assert.equal(more.getAttribute("aria-label"), "Aussi à l'œuvre : Liszt, Satie");
  const listed = findAll("[data-test=board-card-more-item]");
  assert.deepEqual(listed.map((x) => text(x)), ["Liszt", "Satie"]);
  (listed[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.agent, [["satie"]]);
  assert.equal((await mount(CardTile, props(placed(RUNNING), faces(RAVEL, [VERDI])))).find("[data-test=board-card-more]"), null);
});

test("an agent off the team shows its initial and links to its session", async () => {
  const { find } = await mount(CardTile, props(placed(RUNNING), faces(RAVEL, [OUTSIDER])));
  const face = find("[data-test=board-card-face]")!;
  assert.equal(face.tagName, "A");
  assert.equal(face.getAttribute("href"), "/sessions/s-zz");
  assert.equal(face.getAttribute("aria-label"), "Ouvrir la session de Zoé (hors équipe)");
  assert.equal(face.querySelector(".persona__initial")!.textContent, "Z");
});

test("the sessions' count stays only when the row is empty", async () => {
  const quietRavel: TileAgent = { ...RAVEL, state: "silencieux", presence: "quiet" };
  const alone = await mount(CardTile, props(placed({ handler: "id-12", handler_name: "card-12", handler_agent: "ravel" }), faces(quietRavel)));
  assert.equal(text(alone.find("[data-test=board-card-agent] span:not(.persona__face)")), "silencieux");
  assert.equal(alone.find("[data-test=board-card-agent]")!.getAttribute("data-presence"), "quiet");
  assert.equal(alone.find("[title='Ses sessions au travail']"), null);
  const headless = await mount(CardTile, props(placed({ active: 2 }), faces(null, [VERDI])));
  assert.equal(headless.find("[data-test=board-card-agent]"), null);
  assert.equal(headless.findAll("[data-test=board-card-face]").length, 1);
  assert.equal(headless.find("[title='Ses sessions au travail']"), null);
  const none = await mount(CardTile, props(placed()));
  assert.equal(none.find("[role=group]"), null);
  assert.equal(text(none.find("[title='Ses sessions au travail']")), "—");
});

const depositTo = (type: string) => `/cards/12?vue=${type}`;

const ASKED = (asked: "required" | "optional", count = 0) => ({ id: "demo", label: "La démo", count, asked });

test("a pill is a link to its type's tab, a demand too, and each says its label and its state", async () => {
  const { find, findAll } = await mount(CardTile, props(placed({ deposited: [{ id: "framing", label: "Le cadrage", count: 1, asked: "" }, ASKED("required")] }), { depositTo }));
  const [framing, demo] = findAll(".cardtile__deposit");
  assert.deepEqual([framing!.tagName, framing!.getAttribute("href"), framing!.getAttribute("aria-label"), framing!.getAttribute("title")], ["A", "/cards/12?vue=framing", "Ouvrir Le cadrage, 1 fichier", null]);
  assert.deepEqual([demo!.tagName, demo!.getAttribute("href"), demo!.getAttribute("data-asked")], ["A", "/cards/12?vue=demo", "required"]);
  assert.equal(demo!.getAttribute("title"), "La démo : demandé · obligatoire · manquant");
  assert.equal(demo!.getAttribute("aria-label"), "Ouvrir La démo : demandé · obligatoire · manquant");
  assert.equal(text(demo!), "La démo");
  assert.equal(demo!.innerHTML.includes("hand-helping"), true);
  assert.equal(framing!.innerHTML.includes("hand-helping"), false);
  assert.equal(find("[data-none]"), null);
});

test("an optional demand says so, in its border's data and in its words", async () => {
  const { findAll } = await mount(CardTile, props(placed({ deposited: [ASKED("optional")] }), { depositTo }));
  const [demo] = findAll(".cardtile__deposit");
  assert.equal(demo!.getAttribute("data-asked"), "optional");
  assert.equal(demo!.getAttribute("title"), "La démo : demandé · facultatif · manquant");
  assert.equal(demo!.getAttribute("aria-label"), "Ouvrir La démo : demandé · facultatif · manquant");
});

test("a deposit made before the demand keeps its count and carries the mark", async () => {
  const { findAll } = await mount(CardTile, props(placed({ deposited: [ASKED("required", 2)] }), { depositTo }));
  const [demo] = findAll(".cardtile__deposit");
  assert.equal(text(demo!), "La démo · 2");
  assert.equal(demo!.innerHTML.includes("hand-helping"), true);
  assert.equal(demo!.getAttribute("aria-label"), "Ouvrir La démo, 2 fichiers : demandé · obligatoire · manquant");
  assert.equal(demo!.getAttribute("title"), "La démo : demandé · obligatoire · manquant");
});

test("without a page for its tab, a pill is inert, a demand too", async () => {
  const { findAll } = await mount(CardTile, props(placed({ deposited: [{ id: "framing", label: "Le cadrage", count: 1, asked: "" }, ASKED("required")] })));
  for (const pill of findAll(".cardtile__deposit")) {
    assert.equal(pill.tagName, "SPAN");
    assert.equal(pill.getAttribute("href"), null);
  }
});

test("faces and pills are named in English too", async () => {
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(CardTile, props(placed({ ...RUNNING, deposited: [{ id: "framing", label: "Framing", count: 1, asked: "optional" }, { id: "plan", label: "Plan", count: 2, asked: "" }, { id: "demo", label: "Demo", count: 0, asked: "required" }] }),
      { ...faces({ ...RAVEL, state: "at work" }, [OUTSIDER, { ...VERDI, state: "at work" }], [{ ...BACH, state: "at work" }]), depositTo })); 
    assert.equal(find("[role=group]")!.getAttribute("aria-label"), "Agents on the card");
    assert.equal(find("[data-test=board-card-face]")!.getAttribute("aria-label"), "Open Zoé's session (outside the team)");
    assert.equal(find("[data-test=board-card-more]")!.getAttribute("aria-label"), "Also at work: Bach");
    const [framing, plan, demo] = findAll(".cardtile__deposit");
    assert.deepEqual([plan!.getAttribute("aria-label"), framing!.getAttribute("aria-label"), demo!.getAttribute("aria-label"), demo!.getAttribute("title")],
      ["Open Plan, 2 files", "Open Framing, 1 file: asked for · optional · missing", "Open Demo: asked for · required · missing", "Demo: asked for · required · missing"]);
  });
});

test("a card over its cost or lead target marks that figure, with its words, and the tile shows no other signal for it", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "running", handler: "id-12", handler_name: "card-12", cost_usd: 3.2, missed: ["cost", "lead"] })));
  const skeleton = [...find("[data-test=board-card-skeleton]")!.querySelectorAll("span[title]")];
  const marked = skeleton.filter((x) => x.hasAttribute("data-miss"));
  assert.equal(marked.length, 2);
  assert.match(marked[0]!.getAttribute("title")!, /^Hors cible : le délai/);
  assert.match(marked[1]!.getAttribute("title")!, /^Hors cible : le coût/);
  assert.ok(marked.every((x) => x.getAttribute("aria-label") === x.getAttribute("title")));
  assert.ok(marked.every((x) => x.querySelector("[data-icon=i-lucide-target]") !== null), "the icon becomes the target");
  assert.equal(find("[data-test=board-card]")!.hasAttribute("data-late"), false);
  assert.equal(find(".cardtile__since")!.hasAttribute("data-miss"), false);
});

test("a card over its stay target marks the time since it entered its state", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "running", handler: "id-12", handler_name: "card-12", missed: ["stay"] })));
  const since = find(".cardtile__since")!;
  assert.equal(since.hasAttribute("data-miss"), true);
  assert.match(since.getAttribute("title")!, /^Hors cible : le séjour/);
  assert.equal(find("[data-test=board-card-skeleton] [data-miss]"), null);
});

test("folded, the over-target cost carries the mark, and a lead over its target adds a target icon with its words", async () => {
  const { find, findAll } = await mount(CardTile, props(placed({ word: "running", handler: "id-12", handler_name: "card-12", cost_usd: 3.2, active: 1, missed: ["cost", "lead"] }), { folded: true }));
  const signals = find("[data-test=board-card-signals]")!;
  assert.equal(signals.querySelector(".num[data-miss]")!.textContent, "3,20\u00a0$US");
  const icon = findAll("[data-test=board-card-signals] [data-icon=i-lucide-target]");
  assert.deepEqual(icon.map((i) => i.getAttribute("aria-label")), [tileMiss({ missed: ["lead"] }, FR_TONGUE).lead]);
  const calm = await mount(CardTile, props(placed({ word: "running", handler: "id-12", handler_name: "card-12", cost_usd: 3.2, active: 1, missed: ["cost"] }), { folded: true }));
  assert.equal(calm.find("[data-test=board-card-signals] [data-icon=i-lucide-target]"), null);
});

test("a card with no target missed draws what it drew before: no mark, no title on its figures", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "running", handler: "id-12", handler_name: "card-12", cost_usd: 3.2 })));
  assert.equal(find("[data-miss]"), null);
  assert.equal(find("[data-test=board-card-skeleton] [aria-label]"), null);
  assert.equal(find("[data-test=board-card-skeleton] [data-icon=i-lucide-target]"), null);
  assert.deepEqual([...find("[data-test=board-card-skeleton]")!.querySelectorAll("span[title]")].map((x) => x.getAttribute("title")), ["Temps de la carte", "Coût de ses sessions, sous-sessions comprises", "Ses sessions au travail"]);
});

test("a card whose title is provisional says so for the style to dim it, and a titled one does not", async () => {
  const m = await mount(CardTile, props(placed({}, { title_provisional: true })));
  assert.equal(m.find("[data-test=board-card]")!.hasAttribute("data-provisional"), true);
  m.unmount();
  const titled = await mount(CardTile, props(placed({}, { title_provisional: false })));
  assert.equal(titled.find("[data-test=board-card]")!.hasAttribute("data-provisional"), false);
  titled.unmount();
});

test("a card queued because the quota cut its handler says why, when it resumes and its place, and leads to the quota; a card put aside stays « Gelée »", async () => {
  const cut = placed({ word: "queued", handler: "id-12", handler_name: "card-12", quota_cut_at: "2026-11-09T11:48:00Z" });
  const { find } = await mount(CardTile, props(cut, { quotaTurn: 2 }), undefined, [[QUOTA_RESET, ref("2026-11-09T16:00:00Z")]]);
  assert.equal(text(find("[data-test=board-card-band] b")), "En file · n° 2");
  const message = find("[data-test=board-card-message]")!;
  assert.match(text(message)!, /^Le quota est atteint : son handler reprend à \d{2}:\d{2}, ou dès qu'on le relance \(n° 2\)/);
  assert.match(text(message)!, /arrêtée par le quota à \d{2}:\d{2}$/);
  assert.equal(find("[data-test=board-card-quota]")!.getAttribute("href"), "/observability/quota");
  const aside = await mount(CardTile, props(placed({ word: "paused", quota_cut_at: "2026-11-09T11:48:00Z", paused_since: "2026-11-09T11:00:00Z" })), undefined, [[QUOTA_RESET, ref("2026-11-09T16:00:00Z")]]);
  assert.equal(text(aside.find("[data-test=board-card-band] b")), "Gelée");
  assert.equal(aside.find("[data-test=board-card-quota]"), null);
});

const ask = (o = {}) => ({ id: 4, actor: "s1", actor_name: "Schubert", agent: "", has_face: false, at: "2026-11-09T11:50:00Z", by: "", kind: "question", label: "Question au Directeur", text: "Je fusionne ?", answerable: [{ id: "answer", label: "Réponse", answers: "question", by: "director" }], ...o });
const receipt = (o = {}) => ({ at: "2026-11-09T11:55:00Z", line: 5, to: 4, recipient: "s1", recipient_name: "Schubert", step: "sent" as "sent" | "read" | "resumed", read_at: "", resumed_at: "", said: "", lost_at: "2026-11-09T12:00:00Z", until: "", ...o });

test("a question that waits says who asks and what, and answers in place: reply is relayed with the card", async () => {
  const { find, emitted } = await mount(CardTile, props(placed({ word: "asks" }, { waiting: [ask()] })));
  assert.match(text(find("[data-test=question-who]"))!, /Schubert/);
  assert.equal(text(find("[data-test=question-text]")), "Je fusionne ?");
  assert.equal(find("[data-test=receipt]"), null);
  (find("[data-test=question-reply]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const area = find("textarea") as HTMLTextAreaElement;
  area.value = "Oui.";
  area.dispatchEvent(new Event("input", { bubbles: true }));
  await new Promise((r) => setTimeout(r, 0));
  area.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));
  assert.deepEqual(emitted.reply, [[12, { kind: "answer", to: 4, text: "Oui." }]]);
});

test("the handler's own question shows its author too, and no receipt", async () => {
  const { find } = await mount(CardTile, props(placed({ word: "asks", handler: "id-12", handler_name: "Vivaldi" }, { waiting: [ask({ actor: "id-12", actor_name: "Vivaldi" })] })));
  assert.match(text(find("[data-test=question-who]"))!, /Vivaldi/);
  assert.equal(find("[data-test=receipt]"), null);
});

test("an answer given draws its receipt in place of the question, « Non reçue » once the 5 minutes passed; retell is relayed", async () => {
  const { find, emitted } = await mount(CardTile, props(placed({ word: "handed" }, { answered: [receipt()] }), { clock: () => NOW + 1000 }));
  assert.equal(find("[data-test=question-who]"), null);
  assert.equal(find("[data-test=receipt]")!.getAttribute("data-k"), "lost");
  (find("[data-test=receipt-retell]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.retell, [[12, 5]]);
});

test("a tile with a receipt rests: a tick draws nothing again until the receipt's lost_at comes, then its « Non reçue »", async () => {
  const at = ref(NOW - 2000);
  const { find, updates } = await mount(CardTile, props(placed({ word: "handed" }, { answered: [receipt()] }), { clock: () => at.value }));
  assert.equal(find("[data-test=receipt]")!.getAttribute("data-k"), "sent");
  updates();
  at.value += 1000;
  await nextTick();
  assert.deepEqual(updates(), {});
  at.value += 1000;   // its lost_at, 12:00, comes
  await nextTick();
  assert.equal(find("[data-test=receipt]")!.getAttribute("data-k"), "lost");
});

test("a card with figures out of range is marked with an icon and its count, unfolded as folded; one in range carries no mark", async () => {
  for (const folded of [false, true]) {
    const { find, findAll } = await mount(CardTile, props(placed({ word: "running", handler: "id-12", handler_name: "card-12" }, { out: ["cost", "lead", "lines"] }), { folded }));
    const marks = findAll("[data-out]");
    assert.equal(marks.length, 1);
    assert.equal(marks[0]!.getAttribute("aria-label"), "3 hors plage : Coût, Délai, Lignes nettes");
    assert.ok(marks[0]!.querySelector("[data-icon=i-lucide-triangle-alert]") !== null, "the icon speaks beside the colour");
    assert.match(text(marks[0]!)!, folded ? /^3$/ : /^3 hors plage$/);
    const calm = await mount(CardTile, props(placed({ word: "running", handler: "id-12", handler_name: "card-12" }, { out: [] }), { folded }));
    assert.equal(calm.findAll("[data-out]").length, 0);
    assert.ok(find("[data-test=board-card]") !== null);
  }
});

test("the range mark leaves the target marks as they were", async () => {
  const { findAll } = await mount(CardTile, props(placed({ word: "running", handler: "id-12", handler_name: "card-12", cost_usd: 3.2, missed: ["cost"] }, { out: ["cost", "lines"] })));
  assert.equal(findAll("[data-miss]").length, 1);
  assert.equal(findAll("[data-out]").length, 1);
});

const mark = { mark: ({ card }: { card: { id: number } }) => h("a", { "data-test": "mark", href: `#${card.id}` }, "↻") };
const HANDLER = { id: "farrenc", name: "Farrenc", has_face: false, presence: "", state: "", to: "" };

test("470:C5 the page's mark ends the agent's line; without an agent, the band; folded, the signals; no mark, nothing", async () => {
  const withAgent = await mount(CardTile, props(placed(), { faces: { handler: HANDLER, others: [], more: [] } }), mark);
  assert.equal(withAgent.find("[data-test=board-card] [data-test=mark]")!.parentElement!.classList.contains("cardtile__faces"), true);
  assert.equal(withAgent.find("[data-test=mark]")!.previousElementSibling!.getAttribute("data-test"), "board-card-agent");
  assert.equal(withAgent.find("[data-test=mark]")!.getAttribute("href"), "#12");
  const bare = await mount(CardTile, props(placed()), mark);
  assert.equal(bare.find("[data-test=mark]")!.parentElement!.getAttribute("data-test"), "board-card-band");
  const folded = await mount(CardTile, props(placed(), { folded: true }), mark);
  assert.equal(folded.find("[data-test=mark]")!.parentElement!.getAttribute("data-test"), "board-card-signals");
  const none = await mount(CardTile, props(placed(), { faces: { handler: HANDLER, others: [], more: [] } }));
  assert.equal(none.find("[data-test=mark]"), null);
});

const due = (): [PlacedCard, PlacedCard] => {
  const at = { handler: "id-12", handler_name: "card-12" };
  const before = placed({ word: "running", ...at });
  const after = placed({ word: "awaits", ...at, deposited: [{ id: "demo", label: "La démo", count: 1, asked: "" }] }, { awaited: [FRAMING] });
  return [before, after];
};
test("532:C5 a steady tile keeps without the message and the deposits its card gains while the page is open", async () => {
  const [before, after] = due();
  const { find, set } = await mount(CardTile, props(before), undefined, [[TILE_STEADY, ref(true)]]);
  assert.ok(!find("[data-test=board-card-message]"));
  await set({ placed: after });
  assert.equal(find("[data-test=board-card]")!.getAttribute("data-activity"), "awaits", "what the card is doing still says it");
  assert.ok(!find("[data-test=board-card-message]"), "no message added");
  assert.ok(!find("[data-test=board-card-deposits]"), "no line of deposits added");
});
test("532:C5 a tile that is not steady, or that arrives with them, draws them", async () => {
  const [before, after] = due();
  const free = await mount(CardTile, props(before));
  await free.set({ placed: after });
  assert.ok(free.find("[data-test=board-card-message]"), "not steady: the message comes");
  assert.ok(free.find("[data-test=board-card-deposits]"), "not steady: the deposits come");
  const arriving = await mount(CardTile, props(after), undefined, [[TILE_STEADY, ref(true)]]);
  assert.ok(arriving.find("[data-test=board-card-message]") && arriving.find("[data-test=board-card-deposits]"), "drawn with them at the arrival: steady keeps them");
});
test("532:C5 a tile drawn on an answer of before takes what the page's own read brings it, and holds still from then on", async () => {
  const [before, after] = due(), steady = ref(false), follows = [{ id: 704, title: "Page d'un lot", state: "Revue", board_name: "", lost: "" as const }];
  const { find, set } = await mount(CardTile, props(before), undefined, [[TILE_STEADY, steady]]);
  assert.equal(find("[data-test=board-card]")!.hasAttribute("data-steady"), true, "its message is on one line from the first");
  await set({ placed: after });
  assert.ok(find("[data-test=board-card-message]") && find("[data-test=board-card-deposits]"), "what came between the two");
  steady.value = true;
  await set({ placed: { ...after, follows } });
  assert.ok(find("[data-test=board-card-message]") && find("[data-test=board-card-deposits]"));
  assert.ok(!find(".cardtile__follow"), "what comes later waits for the next arrival");
});
test("532:C5 a steady tile's message stays live, whatever its kind, on one line whose full text is in its title", async () => {
  const text = (find: (s: string) => Element | null) => find("[data-test=board-card-message]")?.textContent?.replace(/\s+/g, " ").trim();
  const { find, set } = await mount(CardTile, props(placed({ word: "paused", paused_reason: "le quota" })), undefined, [[TILE_STEADY, ref(true)]]);
  const said = text(find)!;
  assert.equal(find("[data-test=board-card]")!.hasAttribute("data-steady"), true, "the tile says it holds its height");
  await set({ placed: placed({ word: "awaits" }, { awaited: [FRAMING] }) });
  assert.notEqual(text(find), said, "the message follows the card, with no reload");
  assert.equal(find("[data-test=board-card-message]")!.getAttribute("title")?.replace(/\s+/g, " ").trim(), text(find), "the whole text stays readable");
  const free = await mount(CardTile, props(placed({ word: "paused" })));
  assert.equal(free.find("[data-test=board-card]")!.hasAttribute("data-steady"), false, "a page that does not say steady keeps its tiles as they were");
});

const FOLLOWED = { id: 704, title: "Page d'un lot", state: "Revue", board_name: "", lost: "" as const };
const following = (lit = ref(0)) => [[TILE_FOLLOW, { to: (c: { id: number }) => `/cards/${c.id}`, shown: () => true, spot: () => {}, lit }]] as never;
const FOLLOWING = following();

test("640: the tile says the card it follows under its title, folded among its signals, and the parent card's tile does not", async () => {
  const card = placed({}, { follows: [FOLLOWED] });
  const open = await mount(CardTile, props(card), undefined, FOLLOWING);
  assert.equal(open.find(".cardtile__title + .cardtile__follow a")!.getAttribute("href"), "/cards/704");
  const folded = await mount(CardTile, props(card, { folded: true }), undefined, FOLLOWING);
  assert.equal(folded.find(".cardtile__signals > .cardtile__follow-pip:first-child a")!.getAttribute("href"), "/cards/704");
  const mother = await mount(CardTile, props(card, { meta: { parent: 12, title: "T", cards: [], done: 0, total: 0, waiting: 0, columns: [] } }), undefined, FOLLOWING);
  assert.equal(mother.find(".cardtile__follow-to"), null);
});

test("640: a steady tile does not grow by a subscription taken while the page is open, and its line stays live", async () => {
  const provided = [...(FOLLOWING as unknown as [symbol, unknown][]), [TILE_STEADY, ref(true)]] as never;
  const late = await mount(CardTile, props(placed()), undefined, provided);
  await late.set({ placed: placed({}, { follows: [FOLLOWED] }) });
  assert.ok(!late.find(".cardtile__follow"));
  const folded = await mount(CardTile, props(placed(), { folded: true }), undefined, provided);
  await folded.set({ placed: placed({}, { follows: [FOLLOWED] }) });
  assert.ok(!folded.find(".cardtile__follow-pip"), "nor among the signals of one folded");
  const early = await mount(CardTile, props(placed({}, { follows: [FOLLOWED] })), undefined, provided);
  await early.set({ placed: placed({}, { follows: [{ ...FOLLOWED, state: "Livraison" }] }) });
  assert.match(text(early.find(".cardtile__follow"))!, /Livraison/);
});

/** The tile drawn, lit or not, on a screen where `corner` is what is read at its corners: the tile itself (entire), or nothing of it. */
async function spotted(corner: "itself" | "hidden", more = {}) {
  const lit = ref(0), scrolled: unknown[] = [];
  const tile = await mount(CardTile, props(placed(), more), undefined, following(lit));
  const el = tile.find("article") as HTMLElement;
  el.scrollIntoView = (o) => { scrolled.push(o); };
  document.elementFromPoint = () => (corner === "itself" ? el : document.body);
  return { lit, scrolled, el, title: tile.find(".cardtile__title"), unmount: tile.unmount };
}

test("640:C9 the tile whose card is lit stands out and takes the focus on its title, without a scroll when it is entire on screen", async () => {
  const { lit, scrolled, el, title } = await spotted("itself");
  assert.equal(el.hasAttribute("data-flash"), false);
  lit.value = 12;
  await nextTick();
  assert.equal(el.hasAttribute("data-flash"), true);
  assert.equal(document.activeElement, title);
  assert.deepEqual(scrolled, []);
  lit.value = 0;
  await nextTick();
  assert.equal(el.hasAttribute("data-flash"), false);
  lit.value = 13;
  await nextTick();
  assert.equal(el.hasAttribute("data-flash"), false);
});

test("640:C9 hidden, folded or a parent card's, it comes to the middle of the screen", async () => {
  for (const more of [{}, { folded: true }, { meta: { parent: 12, title: "T", cards: [], done: 0, total: 0, waiting: 0, columns: [] } }]) {
    const { lit, scrolled, el } = await spotted("hidden", more);
    lit.value = 12;
    await nextTick();
    assert.equal(el.hasAttribute("data-flash"), true);
    assert.deepEqual(scrolled, [{ block: "center", inline: "center" }], "at once: no glide");
  }
});

/** The frames the tile watches its scroll on, run by hand: `ms` of them, each `each` after the one before. */
function film(t: TestContext) {
  let next: FrameRequestCallback | undefined, now = 0;
  t.mock.method(globalThis, "requestAnimationFrame", (f: FrameRequestCallback) => { next = f; return 1; });
  t.mock.method(globalThis, "cancelAnimationFrame", () => { next = undefined; });
  return { run: (ms: number, each = 16) => { for (const end = now + ms; next && now < end;) { const f = next; next = undefined; f(now += each); } }, watched: () => !!next };
}

test("640:C9 once the scroll is over, a tile it left off screen is brought back at once; one that arrived is left alone", async (t) => {
  let corner: "itself" | "hidden" = "hidden";
  const { run, watched } = film(t);
  const { lit, scrolled, el } = await spotted("hidden");
  document.elementFromPoint = () => (corner === "itself" ? el : document.body);
  const middle = { block: "center", inline: "center" };
  lit.value = 12;
  await nextTick();
  run(100);
  assert.deepEqual(scrolled, [middle], "the tiles above it may still take their height");
  run(100);
  assert.deepEqual(scrolled, [middle, middle]);
  corner = "itself";
  run(200);
  assert.deepEqual([scrolled.length, watched()], [2, false]);
  lit.value = 0;
  await nextTick();
});

test("640:C9 where the frames are slow, the tile is watched no longer: the reader who then goes elsewhere is not brought back to it", async (t) => {
  const { run, watched } = film(t);
  const { lit, scrolled } = await spotted("itself");
  lit.value = 12;
  await nextTick();
  run(360, 180);
  assert.deepEqual([scrolled.length, watched()], [0, false]);
  lit.value = 0;
  await nextTick();
});

test("640:C9 a ring out before the scroll is over leaves the tile to arrive, until another card is lit, the reader scrolls or it leaves", async (t) => {
  const { run } = film(t);
  const at = async (after: (lit: { value: number }, unmount: () => void) => unknown) => {
    const { lit, scrolled, unmount } = await spotted("hidden");
    lit.value = 12;
    await nextTick();
    lit.value = 0;   // a slow page: its frames come late, the ring's end does not
    await nextTick();
    await after(lit, unmount);
    run(200);
    return scrolled.length;
  };
  assert.equal(await at(() => {}), 2);
  assert.equal(await at((lit) => { lit.value = 13; }), 1);
  for (const own of ["wheel", "touchmove", "pointerdown", "keydown"]) assert.equal(await at(() => window.dispatchEvent(new Event(own))), 1, own);
  assert.equal(await at((_, unmount) => unmount()), 1);
});

const waited = (id: number, state: string, tone: PlacedCard["blockers"][number]["tone"]) => ({ id, state, tone });
const pills = (el: Element | null) => [...(el?.querySelectorAll(".dep") ?? [])].map((d) => [text(d), d.getAttribute("data-tone"), d.getAttribute("href")]);

test("641:C9 a card that waits for others says so: its Go, each card it waits for with its state and tone, linked to it, and how many arrived", async () => {
  const p = placed({ word: "blocked", handler: "id-12" }, { blockers: [waited(9, "À valider", "director"), waited(10, "Cadrage", "blocked")], arrived: 1 });
  const { find } = await mount(CardTile, props(p));
  assert.deepEqual(parts(find("[data-test=board-card-band]")), ["En attente", "depuis 12 min"]);
  const line = find("[data-test=board-card-waits]")!;
  assert.equal(text(line.querySelector(".cardtile__go")), "Go");
  assert.deepEqual(pills(line), [["9À valider", "director", "/boards/self/cards/9"], ["10Cadrage", "blocked", "/boards/self/cards/10"]]);
  assert.equal(text(line.querySelector("[data-test=board-card-arrived]")), "1/3");
  assert.equal(find("[data-test=board-relaunch]"), null);
});

test("641:C9 a card at work does not say it waits, unless a card it waits for will not arrive", async () => {
  const running = await mount(CardTile, props(placed({ word: "running" }, { blockers: [waited(9, "Cadrage", "working")] })));
  assert.equal(running.find("[data-test=board-card-waits]"), null);
  const lost = await mount(CardTile, props(placed({ word: "asks" }, { blockers: [waited(9, "Fermée", "failed")] })));
  assert.deepEqual(pills(lost.find("[data-test=board-card-waits]")), [["9Fermée", "failed", "/boards/self/cards/9"]]);
  assert.equal(lost.find("[data-test=board-card-waits] .cardtile__go"), null);
});

test("641:C9 a folded card that waits says by a lock the first card it waits for, and how many more", async () => {
  const p = placed({ word: "blocked" }, { blockers: [waited(9, "Cadrage", "blocked"), waited(10, "Plan", "blocked")] });
  const { find } = await mount(CardTile, props(p, { folded: true }));
  const sign = find("[data-test=board-card-signals] [data-test=board-card-waits]")!;
  assert.equal(text(sign), "9 +1");
  assert.equal(sign.getAttribute("title"), "Attend 9 (Cadrage), 10 (Plan)");
  const lost = await mount(CardTile, props(placed({ word: "idle" }, { blockers: [waited(9, "Fermée", "failed")] }), { folded: true }));
  assert.ok(lost.find('[data-test=board-card-signals] [aria-label="À l\'arrêt"]'), "it keeps its own state beside the lock");
});

test("641:C9 a card that awaits its verdict says what it frees, dashed with a lock for a card that waits for another too", async () => {
  const p = placed({ word: "awaits" }, { awaited: [FRAMING], unblocks: [{ id: 10, still: [] }, { id: 21, still: [10] }] });
  const { find } = await mount(CardTile, props(p));
  const line = find("[data-test=board-card-frees]")!;
  assert.match(text(line)!, /^Débloque/);
  assert.equal(line.getAttribute("title"), "débloque 10 ; 21 attend aussi 10");
  assert.deepEqual(pills(line), [["10", null, "/boards/self/cards/10"], ["21", null, "/boards/self/cards/21"]]);
  assert.deepEqual([...line.querySelectorAll(".dep")].map((d) => [d.hasAttribute("data-partial"), d.childElementCount > 1]), [[false, false], [true, true]]);
});

test("hydrated after its page, a tile draws first at the time the server drew it at, then at the clock's: its HTML is never at odds", async () => {
  const p = props(placed({ word: "asks", handler: "id-12", handler_name: "card-12" }));
  const page = (now: number) => {
    const app = createSSRApp({ render: () => h(CardTile, { ...p, clock: () => now }) });
    app.use(i18n);
    app.provide(TILE_DRAWN_AT, NOW);
    return app;
  };
  const el = document.createElement("div");
  el.innerHTML = await renderToString(page(NOW));
  const said: unknown[] = [], warn = console.warn, error = console.error;
  console.warn = console.error = (...a: unknown[]) => { said.push(a[0]); };
  const app = page(NOW + 5 * 60_000);
  try { app.mount(el); assert.match(text(el)!, /depuis 12 min/); await nextTick(); } finally { console.warn = warn; console.error = error; }
  assert.deepEqual(said.filter((x) => String(x).includes("ydration")), []);
  assert.match(text(el)!, /depuis 17 min/, "then it goes on with the clock");
  app.unmount();
});

test("a card on time, one twice over its board's threshold and one six times over have three tones, and only the late ones wear a badge", async () => {
  const at = async (late_by: number) => (await mount(CardTile, props(placed({ word: "awaits", late: late_by > 0, late_by }))));
  const shown = [];
  for (const n of [0, 2, 6]) { const { find } = await at(n); shown.push([find("[data-test=board-card]")!.getAttribute("data-late"), text(find(".cardtile__late")) ?? ""]); }
  assert.deepEqual(shown, [["calm", ""], ["warn", "en retard"], ["bad", "très en retard"]]);
});

test("a tile with one figure out of range names it; folded, its number carries that name", async () => {
  const one = placed({ word: "running", handler: "id-12", handler_name: "card-12" }, { out: ["lead"] });
  assert.equal(text((await mount(CardTile, props(one))).find("[data-out]")), "Délai hors plage");
  assert.equal((await mount(CardTile, props(one, { folded: true }))).find("[data-out]")!.getAttribute("title"), "Délai hors plage");
});

test("a sub-card says its mother's number, folded or not, and leads to her page once open; a card of no mother says none", async () => {
  const p = placed({ word: "running" });
  const sub = { ...p, card: { ...p.card, parent: 16 } };
  const open = await mount(CardTile, props(sub));
  assert.equal(text(open.find("[data-test=board-card-up]")), "↑ n° 16");
  assert.match(open.find("[data-test=board-card-up]")!.getAttribute("href")!, /\/16$/);
  assert.equal(text((await mount(CardTile, props(sub, { folded: true }))).find("[data-test=board-card-up]")), "↑ n° 16");
  assert.equal((await mount(CardTile, props(p))).find("[data-test=board-card-up]"), null);
});
