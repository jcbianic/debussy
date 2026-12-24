import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import type { PlacedActivity, PlacedCard, TileAgent } from "./tile.ts";
import { columnsNeed, splitFolded, tileFolded, tileFollow, tileActivity, tileAwaitedText, tileBand, tileCost, tileMessage, tileMiss, tileLate, tileOut, tileFaces, tileReports, tileSince, tileTheirs, tileTime, tileWait, quotaTurns, spanAt } from "./tile.ts";
import { ago, elapsed } from "./format.ts";
const FR_TONGUE = tongueOf("fr");

const QUIET: PlacedActivity = { word: "manual", since: "", late: false, late_by: null, stalled: false, handler: "", handler_name: "", handler_agent: "", active: 0, at_work: [], participants: [], cost_usd: 0, deposited: [], jobs: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "", waits_for: "", waits_on: [], waits_at: "", kept_by: "", failure: "", quota_cut_at: "", missed: [] };
const NOW = Date.parse("2026-11-09T12:00:00Z");
const on = (activity: Partial<PlacedActivity>, awaited: PlacedCard["awaited"] = [], waiting: PlacedCard["waiting"] = []): PlacedCard => ({
  held: [],
  card: { tuning: null, pull: "", pull_url: "", id: 1, title: "T", learns: "", theme: "", lot: "", learns_name: "", asked_from: "", asked_from_name: "", board: "flux", board_name: "Flux", state: "todo", state_at: "", created_at: "2026-11-09T09:00:00Z", updated_at: "", requester: "director", director_name: "", state_label: "", type_label: "", director: "", requester_name: "director", archived_at: null, type: "", issue: "", issue_url: "", routine: "", picked_by: 0, parent: 0 },
  activity: { ...QUIET, ...activity }, awaited, waiting, answered: [], outcome: "", out: [], follows: [], blockers: [], unblocks: [], arrived: 0, title_provisional: false, for_reader: true,
});
const waited = (verb: PlacedActivity["waits_on"][number]["verb"], more: Partial<PlacedActivity["waits_on"][number]> = {}) => ({ verb, label: "", n: 0, place: 0, why: "" as const, verdict: "", agent: "", agent_name: "", session: "", ...more });

test("what a card awaits reads as its decisions' labels, and nothing when it awaits nothing", () => {
  const x = (label: string) => ({ id: label, label, on: [], by: "", options: [] });
  assert.equal(tileAwaitedText({ awaited: [], waiting: [] }, FR_TONGUE), "");
  assert.equal(tileAwaitedText({ awaited: [x("Verdict de cadrage"), x("Validation")], waiting: [] }, FR_TONGUE), "attend : Verdict de cadrage, Validation");
});

const LINE: PlacedCard["waiting"][number] = {
  id: 14, kind: "question", label: "Question au Directeur", by: "director", actor: "session-1", actor_name: "Schubert", agent: "", has_face: false, at: "2026-11-09T11:50:00Z", text: "Une page ou deux ?", answerable: [{ id: "answer", label: "Réponse", by: "director", answers: "question" }],
};

test("a span is worded at spanAt as at the clock, and spanAt moves only when the words do: a second, a minute, an hour, then a day", () => {
  const start = "2026-11-09T12:00:00Z";
  const from = Date.parse(start);
  const words = (now: number) => `${elapsed(start, null, now, FR_TONGUE)} ${ago(start, now, FR_TONGUE)}`;
  const steps = [...Array.from({ length: 400 }, (_, i) => from - 2000 + i * 250), ...Array.from({ length: 400 }, (_, i) => from + 3500_000 + i * 997), ...Array.from({ length: 300 }, (_, i) => from + 86_000_000 + i * 4999)];
  let last = { at: NaN, said: "" };
  for (const now of steps) {
    const at = spanAt(start, now);
    assert.ok(at <= now, `${now}`);
    assert.equal(words(at), words(now), `${now}`);
    if (now >= from + 60_000) assert.equal(at === last.at, words(now) === last.said, `${now}`);
    last = { at, said: words(now) };
  }
  assert.equal(spanAt("x", from), 0);
});

test("the lines that wait for the Director's answer are named after the decisions, and a card may await a line alone", () => {
  const x = (label: string) => ({ id: label, label, on: [], by: "director", options: [] });
  assert.equal(tileAwaitedText({ awaited: [x("Verdict de cadrage")], waiting: [LINE] }, FR_TONGUE), "attend : Verdict de cadrage, Question au Directeur");
  assert.equal(tileAwaitedText({ awaited: [], waiting: [LINE] }, FR_TONGUE), "attend : Question au Directeur");
  assert.deepEqual(tileMessage(on({ word: "asks" }, [], [LINE]), () => NOW, FR_TONGUE), { kind: "asks", text: "attend : Question au Directeur", when: "" });
  const verdict = x("Verdict de cadrage");
  assert.equal(tileMessage(on({ word: "asks" }, [verdict], [LINE]), () => NOW, FR_TONGUE)?.text, "attend : Question au Directeur");
});

test("a card put aside says so, with its reason when it has one", () => {
  const aside = { word: "paused" as const, since: "2026-11-09T11:00:00Z" };
  assert.equal(tileBand({ ...QUIET, ...aside }, undefined, FR_TONGUE), "Gelée");
  assert.equal(tileMessage(on({ ...aside, paused_reason: "le temps de réfléchir" }), () => NOW, FR_TONGUE)?.text, "Gelée : le temps de réfléchir");
  assert.match(tileMessage(on(aside), () => NOW, FR_TONGUE)!.text, /aucun agent ne tourne dessus/);
  assert.equal(tileSince(on(aside), NOW, FR_TONGUE), "depuis 1 h");
});

test("each activity has its band's words and the one gesture the tile offers", () => {
  assert.deepEqual(tileActivity("awaits", FR_TONGUE), { label: "Verdict attendu", icon: "i-lucide-hand", act: "decide" });
  assert.deepEqual(tileActivity("asks", FR_TONGUE), { label: "Réponse attendue", icon: "i-lucide-message-circle", act: "answer" });
  assert.deepEqual(["failed", "idle", "unstarted", "running", "queued", "handed", "manual", "done"].map((w) => tileActivity(w as PlacedActivity["word"], FR_TONGUE).act),
    ["relaunch", "relaunch", "start", "open", "open", "open", "open", "open"]);
  assert.deepEqual(tileActivity("asks", FR_TONGUE), { label: "Réponse attendue", icon: "i-lucide-message-circle", act: "answer" });
  assert.deepEqual(tileActivity("handed", FR_TONGUE), { label: "En charge", icon: "i-lucide-flag", act: "open" });
  assert.notEqual(tileActivity("asks", FR_TONGUE).icon, tileActivity("awaits", FR_TONGUE).icon);
  assert.equal(tileActivity("done", FR_TONGUE).label, "");
  assert.equal(tileActivity("done", FR_TONGUE, "success").icon, "i-lucide-circle-check");
  assert.equal(tileActivity("done", FR_TONGUE, "failure").icon, "i-lucide-circle-x");
  assert.deepEqual(tileActivity("paused", FR_TONGUE), { label: "Gelée", icon: "i-lucide-snowflake", act: "open" });
});

test("a span of time is short; since when, a card that is done says when", () => {
  assert.deepEqual(["2026-11-09T11:59:20Z", "2026-11-09T11:48:00Z", "2026-11-09T09:00:00Z", "2026-11-07T12:00:00Z"].map((s) => elapsed(s, null, NOW, FR_TONGUE)), ["1 min", "12 min", "3 h", "2 j"]);
  assert.equal(elapsed("x", null, NOW, FR_TONGUE), "—");
  assert.equal(tileSince(on({ word: "running", since: "2026-11-09T11:48:00Z" }), NOW, FR_TONGUE), "depuis 12 min");
  assert.equal(tileSince(on({ word: "done", since: "2026-11-07T12:00:00Z" }), NOW, FR_TONGUE), "il y a 2 j");
  assert.equal(tileTime(on({ word: "running" }), NOW, FR_TONGUE), "âge 3 h");
  assert.equal(tileTime(on({ word: "done", since: "2026-11-09T10:00:00Z" }), NOW, FR_TONGUE), "a duré 1 h");
});

test("what its sessions cost, « — » when it owns none", () => {
  assert.equal(tileCost({ ...QUIET, handler: "id-1", cost_usd: 0 }, FR_TONGUE), "0,00\u00a0$US");
  assert.equal(tileCost({ ...QUIET, cost_usd: 1.5 }, tongueOf("en")), "$1.50");
  assert.equal(tileCost(QUIET, FR_TONGUE), "—");
});

test("a tile says one thing under its title, by the card's activity", () => {
  const verdict = { id: "framing", label: "Verdict de cadrage", on: [], by: "director", options: [] };
  const look = { id: "check", label: "Vérification", on: [], by: "", options: [] };
  assert.deepEqual(tileMessage(on({ word: "awaits" }, [verdict]), () => NOW, FR_TONGUE), { kind: "awaits", text: "attend : Verdict de cadrage", when: "" });
  assert.deepEqual(tileMessage(on({ word: "asks" }), () => NOW, FR_TONGUE)?.kind, "asks");
  assert.equal(tileMessage(on({ word: "asks" }), () => NOW, FR_TONGUE)!.text, "attend : les réponses à un questionnaire");
  assert.equal(tileMessage(on({ word: "failed" }), () => NOW, FR_TONGUE)?.kind, "failed");
  assert.equal(tileMessage(on({ word: "queued" }), () => NOW, FR_TONGUE), null);   // a queued card with no wait and no place says nothing: never « capacité pleine »
  assert.match(tileMessage(on({ word: "unstarted" }), () => NOW, FR_TONGUE)!.text, /n'a pas démarré/);
  assert.deepEqual(tileMessage(on({ word: "running", progress: "Plan validé", progress_at: "2026-11-09T11:55:00Z" }), () => NOW, FR_TONGUE),
    { kind: "progress", text: "Plan validé", when: "avancement · il y a 5 min" });
  assert.equal(tileMessage(on({ word: "idle", progress: "Tests verts", progress_at: "2026-11-09T09:00:00Z" }), () => NOW, FR_TONGUE)?.kind, "stale");
  assert.deepEqual(tileMessage(on({ word: "running" }, [look]), () => NOW, FR_TONGUE), { kind: "quiet", text: "attend : Vérification", when: "" });
  assert.equal(tileMessage(on({ word: "manual" }), () => NOW, FR_TONGUE), null);
});

test("an idle card that owes a deposit says what its handler must deposit, before any progress", () => {
  const owes = { word: "idle" as const, waits_for: "handler", waits_on: [waited("redeposit", { label: "Le cadrage", why: "answers" })] };
  assert.deepEqual(tileMessage(on(owes), () => NOW, FR_TONGUE), { kind: "quiet", text: "Son handler doit redéposer « Le cadrage », antérieur aux réponses", when: "" });
  assert.equal(tileMessage(on({ ...owes, progress: "Tests verts", progress_at: "2026-11-09T09:00:00Z" }), () => NOW, FR_TONGUE)?.kind, "quiet");   // the debt comes before the last progress
  assert.equal(tileMessage(on({ word: "idle", progress: "Tests verts", progress_at: "2026-11-09T09:00:00Z" }), () => NOW, FR_TONGUE)?.kind, "stale");   // idle without a wait: as before
  assert.equal(tileMessage(on({ word: "idle" }), () => NOW, FR_TONGUE), null);
  const verdict = { id: "framing", label: "Verdict de cadrage", on: [], by: "director", options: [] };
  assert.equal(tileMessage(on({ word: "awaits", waits_for: "director", waits_on: [waited("decide", { label: "x" })] }, [verdict]), () => NOW, FR_TONGUE)?.text, "attend : Verdict de cadrage");
});

test("a card in its board's line says its place in its band and under its title", () => {
  assert.equal(tileBand({ ...QUIET, word: "queued", turn: 2 }, undefined, FR_TONGUE), "En file · n° 2");
  assert.equal(tileBand({ ...QUIET, word: "running" }, undefined, FR_TONGUE), "En cours");
  assert.equal(tileBand({ ...QUIET, word: "done" }, "Livrée", FR_TONGUE), "Livrée");   // a card that is done shows its state's label
  assert.match(tileMessage(on({ word: "queued", turn: 1 }), () => NOW, FR_TONGUE)!.text, /plein.*n° 1/);
  assert.match(tileMessage(on({ word: "queued", turn: 2, handler: "card-9" }), () => NOW, FR_TONGUE)!.text, /état est plein.*n° 2/);
  assert.match(tileMessage(on({ word: "queued", turn: 1, handler: "card-9", paused: true }), () => NOW, FR_TONGUE)!.text, /état est en pause.*reprise.*n° 1/);   // in line at a state, already at work
});

test("in English, the band, the message and the time say it in English", () => {
  const en = tongueOf("en");
  assert.equal(tileActivity("asks", en).label, "Answer expected");
  assert.equal(tileBand(on({ word: "queued", turn: 2 }).activity, "", en), "Queued · no. 2");
  assert.equal(tileMessage(on({ word: "failed" }), () => NOW, en)?.text, "Its handler failed:");
  assert.equal(tileSince(on({ word: "running", since: "2026-11-09T11:48:00Z" }), NOW, en), "for 12 min");
  assert.equal(tileSince(on({ word: "done", since: "2026-11-06T12:00:00Z" }), NOW, en), "3 d ago");
});

test("a tile says what its card waits for besides the Director, by who the brick names", () => {
  const wait = (word: PlacedActivity["word"], waits_for: string, waits_on: PlacedActivity["waits_on"][number], more: Partial<PlacedActivity> = {}) => on({ word, waits_for, waits_on: [waits_on], ...more });
  const say = (p: PlacedCard) => tileMessage(p, () => NOW, FR_TONGUE);
  const job = waited("job", { n: 415, label: "debussy test", place: 2 });
  assert.equal(say(wait("queued", "job", job)), null);   // the job's mark says it, not the message
  assert.deepEqual(say(wait("running", "job", job, { progress: "Plan validé", progress_at: "2026-11-09T11:55:00Z" })), { kind: "progress", text: "Plan validé", when: "avancement · il y a 5 min" });   // the message shows the progress
  assert.equal(tileWait({ waits_for: "job", waits_on: [job] }, FR_TONGUE), "");   // the job's mark and the rail's list say it, no sentence does
  assert.equal(say(wait("queued", "queue", waited("place", { label: "card-12" })))!.text, "Message à card-12, attend une place");
  assert.equal(say(wait("queued", "queue", waited("below", { label: "card-12" })))!.text, "Message à une sous-session de card-12, attend une place");
  assert.equal(say(wait("queued", "queue", waited("run", { label: "card-12" })))!.text, "Session card-12");
  assert.equal(say(wait("queued", "queue", waited("barrier", { label: "4 sessions en cours sur 4 : en attente d'une place" })))!.text, "4 sessions en cours sur 4 : en attente d'une place");   // the barrier's reason, never « session X »
  assert.equal(tileWait({ waits_for: "stage", waits_on: [waited("stage", { label: "landing" })] }, FR_TONGUE), "Son stage steward l'a en charge");
  assert.equal(tileWait({ waits_for: "director", waits_on: [waited("decide", { label: "un verdict" })] }, FR_TONGUE), "");
  assert.equal(tileWait({ waits_for: "", waits_on: [] }, FR_TONGUE), "");
  assert.match(say(wait("queued", "job", job, { turn: 1, handler: "id-1" }))!.text, /plein.*n° 1/);
  assert.equal(tileBand({ ...QUIET, word: "queued", waits_for: "job", waits_on: [job] }, undefined, FR_TONGUE), "En file");
});

test("what a handler owes is composed here, in the reader's language, from the verb and the board's label", () => {
  const owes = (...waits_on: PlacedActivity["waits_on"]) => ["fr", "en"].map((l) => tileWait({ waits_for: "handler", waits_on }, tongueOf(l as "fr" | "en")));
  assert.deepEqual(owes(waited("deposit", { label: "La démo" })), ["Son handler doit déposer « La démo »", "Its handler must deposit “La démo”"]);
  assert.deepEqual(owes(waited("redeposit", { label: "La démo", why: "feedback" })), ["Son handler doit redéposer « La démo », antérieur aux retours", "Its handler must deposit “La démo” again, it predates the feedback"]);
  assert.deepEqual(owes(waited("redeposit", { label: "La démo", why: "verdict", verdict: "Corriger" })), ["Son handler doit redéposer « La démo », antérieur au verdict « Corriger »", "Its handler must deposit “La démo” again, it predates the verdict “Corriger”"]);
  assert.deepEqual(owes(waited("move", { label: "Validation", verdict: "Validé" })), ["Son handler doit donner suite au verdict « Validation » : Validé", "Its handler must act on the verdict “Validation”: Validé"]);
  assert.equal(owes(waited("deposit", { label: "A" }), waited("deposit", { label: "B" }))[0], "Son handler doit déposer « A », déposer « B »");
});

test("a card that waits for a delegation names its agent, and gives its session and its mission to the link", () => {
  const vivaldi = waited("report", { agent: "zax93m", agent_name: "Vivaldi", session: "s-9", label: "Icônes Lucide" });
  const p = on({ word: "running", waits_for: "delegation", waits_on: [vivaldi] });
  assert.deepEqual(tileMessage(p, () => NOW, FR_TONGUE), { kind: "quiet", text: "Attend le rapport de Vivaldi", when: "", reports: [{ name: "Vivaldi", session: "s-9", mission: "Icônes Lucide" }] });
  assert.equal(tileMessage(p, () => NOW, tongueOf("en"))?.text, "Waiting for Vivaldi's report");
  const two = { waits_for: "delegation", waits_on: [vivaldi, waited("report", { agent: "abc", session: "s-10" })] };
  assert.equal(tileWait(two, FR_TONGUE), "Attend les rapports de Vivaldi, abc");
  assert.equal(tileReports({ ...two, waits_for: "handler" }).length, 0);
});

test("a card that waits says how long it has kept its reader waiting; another Director's is theirs, and says only since when", () => {
  const p = on({ word: "awaits", since: "2026-11-09T03:29:00Z" });
  assert.equal(tileSince(p, NOW, FR_TONGUE), "vous attend depuis 8 h 31 min");
  assert.equal(tileSince({ ...p, for_reader: false }, NOW, FR_TONGUE), "depuis 8 h 31 min");
  assert.deepEqual([tileTheirs(p), tileTheirs({ ...p, for_reader: false }), tileTheirs({ ...on({ word: "running" }), for_reader: false })], [false, true, false]);
});

test("a handed card says its stage steward has it, before what it waits for", () => {
  assert.deepEqual(tileMessage(on({ word: "handed", waits_for: "stage", waits_on: [waited("stage", { label: "landing" })], kept_by: "stage-x" }), () => NOW, FR_TONGUE), { kind: "kept", text: "Son stage steward l'a en charge :", when: "" });
});

test("a tile marks the figures the brick judged over their target, each with its words, and marks none when none was", () => {
  const miss = (missed: PlacedActivity["missed"]) => tileMiss({ ...QUIET, missed }, FR_TONGUE);
  assert.deepEqual(miss([]), { cost: "", lead: "", stay: "" });
  assert.match(miss(["cost"]).cost, /^Hors cible : le coût de la carte dépasse la cible/);
  assert.deepEqual([miss(["cost"]).lead, miss(["cost"]).stay], ["", ""]);
  assert.match(miss(["lead"]).lead, /^Hors cible : le délai/);
  assert.match(miss(["stay"]).stay, /^Hors cible : le séjour/);
  const all = miss(["cost", "lead", "stay"]);
  assert.deepEqual([!!all.cost, !!all.lead, !!all.stay], [true, true, true]);
});

test("a board's columns need their minimum width each and the gaps between them, which the page asks beside its rail", () => {
  assert.equal(columnsNeed(4), 922);
  assert.equal(columnsNeed(1), 220);
  assert.equal(columnsNeed(0), 0);
});

test("in English, a handed card and the figures over their target are said in English", () => {
  const en = tongueOf("en");
  assert.equal(tileMessage(on({ word: "handed", waits_for: "stage", waits_on: [waited("stage", { label: "landing" })], kept_by: "stage-x" }), () => NOW, en)?.text, "Its stage steward has it:");
  assert.equal(tileWait({ ...QUIET, waits_for: "stage", waits_on: [waited("stage", { label: "landing" })] }, en), "Its stage steward has it");
  assert.equal(tileMiss({ ...QUIET, missed: ["lead"] }, en).lead, "Over target: the card's lead time exceeds its board's target");
});

const EN_TONGUE = tongueOf("en");
const TEAM: Record<string, TileAgent> = Object.fromEntries(["ravel", "satie", "verdi", "bach", "liszt"].map((id) => [id, { id, name: id[0]!.toUpperCase() + id.slice(1), has_face: false, state: "" }]));
const WORDS = { working: "au travail", quiet: "silencieux" };
const atWork = (...agents: string[]) => agents.map((agent) => ({ agent, agent_name: agent, session: `s-${agent}` }));
const sessionTo = (id: string) => `/sessions/${id}`;
const faces = (activity: Partial<PlacedActivity>, team = TEAM, words = WORDS) => tileFaces({ ...QUIET, participants: activity.at_work ?? [], ...activity }, team, words, sessionTo);

test("the handler comes first, then the agents at work in the brick's order", () => {
  const f = faces({ handler_agent: "ravel", active: 1, at_work: atWork("verdi", "satie") });
  assert.equal(f.handler?.id, "ravel");
  assert.deepEqual(f.others.map((x) => x.id), ["verdi", "satie"]);
  assert.deepEqual(f.more, []);
});

test("beyond three faces the rest is counted apart", () => {
  const four = atWork("satie", "verdi", "bach", "liszt");
  const withHandler = faces({ handler_agent: "ravel", active: 1, at_work: four });
  assert.deepEqual([withHandler.others.map((x) => x.id), withHandler.more.map((x) => x.id)], [["satie", "verdi"], ["bach", "liszt"]]);
  const without = faces({ at_work: four });
  assert.equal(without.handler, null);
  assert.deepEqual([without.others.map((x) => x.id), without.more.map((x) => x.id)], [["satie", "verdi", "bach"], ["liszt"]]);
});

test("an agent of the team is drawn from the team, at work; one off the team by its name, linked to its session", () => {
  const f = faces({ at_work: [{ agent: "satie", agent_name: "satie", session: "s1" }, { agent: "zz", agent_name: "Zoé", session: "s2" }] });
  assert.deepEqual(f.others[0], { ...TEAM.satie, state: "au travail", presence: "working" });
  assert.deepEqual(f.others[1], { id: "zz", name: "Zoé", has_face: false, state: "", to: "/sessions/s2" });
});

test("every participant is drawn, those who finished quiet, those at work at work, the handler first, three faces at most", () => {
  const all = atWork("satie", "verdi", "bach");
  const f = faces({ handler_agent: "ravel", active: 1, at_work: atWork("verdi"), participants: all });
  assert.deepEqual(f.others.map((x) => [x.id, x.presence, x.state]), [["satie", "quiet", "silencieux"], ["verdi", "working", "au travail"]]);
  assert.deepEqual(f.more.map((x) => [x.id, x.presence]), [["bach", "quiet"]]);
  assert.deepEqual(faces({ participants: all }).others.map((x) => x.presence), ["quiet", "quiet", "quiet"]);
});

test("a handler with no session at work is quiet, in the reader's words", () => {
  const working = { ...TEAM, ravel: { ...TEAM.ravel!, state: "au travail", presence: "working" as const } };
  assert.equal(faces({ handler_agent: "ravel", active: 1 }, working).handler?.state, "au travail");
  const fr = faces({ handler_agent: "ravel", active: 0 }, working, { working: tongueOf("fr").t("board.presence.working"), quiet: tongueOf("fr").t("board.presence.quiet") });
  const en = faces({ handler_agent: "ravel", active: 0 }, working, { working: EN_TONGUE.t("board.presence.working"), quiet: EN_TONGUE.t("board.presence.quiet") });
  assert.deepEqual([fr.handler?.presence, fr.handler?.state, en.handler?.state], ["quiet", "au repos", "at rest"]);
  assert.equal(faces({ handler_agent: "nobody", active: 1 }).handler, null);
});

test("a card queued for the quota says why and when its handler resumes, its place in the order of the cuts, and when it was cut", () => {
  const cut = (id: number, at: string, word = "queued") => ({ card: { id }, activity: { ...QUIET, word, quota_cut_at: at } }) as unknown as PlacedCard;
  const one = cut(7, "2026-11-09T14:12:00Z");
  const m = tileMessage(one, () => NOW, tongueOf("fr"), { reset: "2026-11-09T16:00:00Z", zone: "UTC", turn: 2 })!;
  assert.deepEqual([m.kind, m.text, m.when], ["quiet", "Le quota est atteint : son handler reprend à 16:00, ou dès qu'on le relance (n° 2)", "arrêtée par le quota à 14:12"]);
  assert.match(tileMessage(one, () => NOW, tongueOf("fr"), { reset: "", zone: "UTC", turn: 0 })!.text, /reprend dès qu'il repart, ou dès qu'on le relance$/);
  assert.equal(tileBand(one.activity, "", tongueOf("fr"), 2), "En file · n° 2");
  assert.equal(tileMessage(cut(8, "2026-11-09T14:12:00Z", "paused"), () => NOW, tongueOf("fr"))!.text, "Gelée par le Directeur : aucun agent ne tourne dessus.");
});

test("the quota's order counts the cards it cut, the first cut first, and leaves out those that resumed", () => {
  const cut = (id: number, at: string, word = "queued") => ({ card: { id }, activity: { ...QUIET, word, quota_cut_at: at } }) as unknown as PlacedCard;
  const turns = quotaTurns([cut(3, "2026-11-09T14:19:00Z"), cut(1, "2026-11-09T14:12:00Z"), cut(2, "2026-11-09T14:13:00Z"), cut(5, "2026-11-09T14:00:00Z", "running"), cut(6, "")]);
  assert.deepEqual([...turns], [[1, 1], [2, 2], [3, 3]]);
});

const FOLDS = { dense: false, splits: {}, cards: {} };
const child = { id: 41, parent: 40 };

test("a card's own gesture beats its mother's order, both ways", () => {
  assert.equal(tileFolded({ ...FOLDS, splits: { 40: true }, cards: { 41: false } }, child, false), false);
  assert.equal(tileFolded({ ...FOLDS, splits: { 40: false }, cards: { 41: true } }, child, false), true);
});

test("a mother's order beats `dense` and her sub-card's state fold, both ways", () => {
  assert.equal(tileFolded({ ...FOLDS, dense: false, splits: { 40: true } }, child, false), true);
  assert.equal(tileFolded({ ...FOLDS, dense: true, splits: { 40: false } }, child, true), false);
  assert.equal(tileFolded({ ...FOLDS, splits: { 40: true } }, child, false), true);
  assert.equal(tileFolded({ ...FOLDS, splits: { 40: false } }, child, true), false);
});

test("with no order, a card is folded by `dense` or by its state", () => {
  assert.equal(tileFolded(FOLDS, child, false), false);
  assert.equal(tileFolded(FOLDS, child, true), true);
  assert.equal(tileFolded({ ...FOLDS, dense: true }, child, false), true);
});

test("a card with no mother ignores the splits", () => {
  assert.equal(tileFolded({ ...FOLDS, splits: { 0: true } }, { id: 7, parent: 0 }, false), false);
});

test("a mother's fold follows `dense` until she has an order", () => {
  assert.equal(splitFolded(FOLDS, 40), false);
  assert.equal(splitFolded({ ...FOLDS, dense: true }, 40), true);
  assert.equal(splitFolded({ ...FOLDS, dense: true, splits: { 40: false } }, 40), false);
  assert.equal(splitFolded({ ...FOLDS, splits: { 40: true } }, 40), true);
});

test("one figure out of range is said by its name, several by their number with their names in the title, in the reader's language; none says nothing", () => {
  const EN = tongueOf("en");
  assert.equal(tileOut([], FR_TONGUE), null);
  assert.deepEqual(tileOut(["lead"], FR_TONGUE), { text: "Délai hors plage", tip: "Délai hors plage" });
  assert.deepEqual(tileOut(["lead"], EN), { text: "Lead time out of range", tip: "Lead time out of range" });
  assert.deepEqual(tileOut(["cost", "lead", "tests"], FR_TONGUE), { text: "3 hors plage", tip: "3 hors plage : Coût, Délai, Tests ajoutés" });
  assert.deepEqual(tileOut(["cost", "lead", "tests"], EN), { text: "3 out of range", tip: "3 out of range: Cost, Lead time, Tests added" });
});

test("a wait has three tones: on time under its board's threshold, late until four times it, very late beyond; none without a threshold", () => {
  const EN = tongueOf("en");
  assert.deepEqual([null, undefined].map((n) => tileLate(n, FR_TONGUE)), [null, null]);
  assert.deepEqual([0, 1, 2, 3, 4, 6].map((n) => tileLate(n, FR_TONGUE)!.tone), ["calm", "warn", "warn", "warn", "bad", "bad"]);
  assert.deepEqual([0, 2, 6].map((n) => tileLate(n, FR_TONGUE)!.text), ["dans les temps", "en retard", "très en retard"]);
  assert.deepEqual([0, 2, 6].map((n) => tileLate(n, EN)!.text), ["on time", "late", "very late"]);
});

test("640: what a tile says of the cards followed, in French and in English: a board's name, an archived card, several", () => {
  const card = (id: number, more: Partial<PlacedCard["follows"][number]> = {}) => ({ id, title: "Un lot", state: "Revue", board_name: "", lost: "" as const, ...more });
  const follows = [card(7, { lost: "archived" }), card(9, { board_name: "Marketing" })];
  const said = tileFollow(follows, FR_TONGUE);
  assert.deepEqual([said.more, said.head, said.seeAll], [1, "Suit 2 cartes", "Suit 2 cartes : les voir"]);
  assert.equal(said.tip, "Suit 7 « Un lot » · Archivée\n9 « Un lot » · Revue (Marketing)");
  const english = tileFollow(follows, tongueOf("en"));
  assert.equal(english.say(follows[1]!), "Follows 9 “Un lot” · Revue (Marketing)");
  assert.equal(english.head, "Follows 2 cards");
  assert.equal(tileFollow([card(5, { state: "" })], FR_TONGUE).say(card(5, { state: "" })), "Suit 5 « Un lot »");
});
