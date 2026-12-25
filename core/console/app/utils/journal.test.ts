import { test } from "node:test";
import assert from "node:assert/strict";
import { journalDuration, journalEpisodeWaits, journalIntensity, journalToday, journalUtcDay, journalWaits, journalDays, journalEpisodes, journalEpisodeIcon, journalEpisodeStep, journalEpisodeTone, journalFold, journalLineIcon, journalLineText, journalMerge, journalOwner, journalQuery, journalStateStep, JOURNAL_FILTERS, journalFilter, journalFilterOf } from "./journal.ts";
import type { JournalDigest, JournalLine } from "./journal.ts";
import { tongueOf } from "../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");
const EN_TONGUE = tongueOf("en");

const line = (id: number, at: string, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at, actor: "director", actor_name: "director", owner: "card:1", owner_name: "T", parent: "board:b", parent_name: "Boutique", kind: "state", text: "x", note: "", to: 0,
  label: "", weight: "fact", role: "moves", tone: "", state: "x", state_label: "x", state_rank: 0, state_ranks: 1, state_end: "", file: null, files: [], about: "", ...more,
});

test("a card's line says what happened to the card", () => {
  const says = (kind: string, text: string, more: Partial<JournalLine> = {}) => journalLineText({ owner: "card:1", kind, text, ...more }, FR_TONGUE);
  assert.equal(says("created", "Le tableau"), "a créé la carte « Le tableau »");
  assert.equal(says("state", "on-hold"), "a passé la carte à on-hold");
  assert.equal(says("state", "build", { state_label: "Construction" }), "a passé la carte à Construction");
  assert.equal(says("split", "découpée en 2 sous-cartes : 2, 3"), "a découpé la carte en sous-cartes : 2, 3");
  assert.equal(says("type", "analyse"), "a changé le type de la carte : analyse");
  assert.equal(says("renamed", "Un titre précis"), "a renommé la carte : « Un titre précis »");
  assert.equal(says("theme", "La conversation"), "a classé la carte dans le thème « La conversation »");
  assert.equal(says("theme", ""), "a retiré le thème de la carte");
  assert.equal(says("lot", "1.9.0"), "a mis la carte dans le lot « 1.9.0 »");
  assert.equal(says("lot", ""), "a sorti la carte de son lot");
  assert.equal(says("archived", ""), "a archivé la carte");
  assert.equal(says("archived", "en double"), "a archivé la carte : en double");
  assert.equal(says("unarchived", ""), "a désarchivé la carte");
  assert.equal(says("unarchived", "pas en double"), "a désarchivé la carte : pas en double");
  assert.equal(says("paused", "le temps de réfléchir"), "a gelé la carte : le temps de réfléchir");
  assert.equal(says("paused", ""), "a gelé la carte");
  assert.equal(says("resumed", ""), "a dégelé la carte");
  assert.equal(says("relieved", "une version plus claire"), "a relevé le handler : une version plus claire");
  assert.equal(says("recap", "Ce qui a été fait."), "a écrit le récap : Ce qui a été fait.");
  assert.equal(says("pruned", "2 fichiers retirés"), "a élagué les anciennes versions : 2 fichiers retirés");
  assert.equal(says("measured", "mesure 3f2a1c : source +1 −0, test +0 −0 (commité)"), "a mesuré l'arbre : mesure 3f2a1c : source +1 −0, test +0 −0 (commité)");
  assert.equal(says("artifact", "demo.gif"), "a déposé « demo.gif »");
  assert.equal(says("decision", "Validation : Corriger"), "a décidé : Validation : Corriger");
  assert.equal(says("reply", "Quel tri ? : Activité"), "a répondu : Quel tri ? : Activité");
  assert.equal(says("progress", "Plan validé."), "a dit où en est la carte : Plan validé.");
  assert.equal(says("closing", "Livré."), "a clos la carte : Livré.");
  assert.equal(says("demand", "Un prototype."), "a demandé : Un prototype.");
  assert.equal(says("comment", "À revoir."), "a commenté : À revoir.");
});

test("a staged line says its text as the core wrote it, and its icon is the hand's", () => {
  assert.equal(journalLineText({ owner: "card:1", kind: "staged", text: "annoncée à Lander, relève 3" }, FR_TONGUE), "annoncée à Lander, relève 3");
  assert.equal(journalLineIcon({ kind: "staged", role: "hands" }), "i-lucide-handshake");
  assert.equal(journalLineIcon({ kind: "staged" }), "i-lucide-handshake");
});

test("527:C4 a walk line says its text as the core wrote it", () => {
  assert.equal(journalLineText({ owner: "card:1", kind: "walk", text: "étape 2 « Passer gh en async » validée" }, FR_TONGUE), "étape 2 « Passer gh en async » validée");
});

test("a merge line says its text as the core wrote it (« PR #18 fusionnée (code 0) »), and its icon is the merge's", () => {
  assert.equal(journalLineText({ owner: "card:1", kind: "merge", text: "PR #18 fusionnée (code 0)" }, FR_TONGUE), "PR #18 fusionnée (code 0)");
  assert.equal(journalLineIcon({ kind: "merge" }), "i-lucide-git-merge");
});

test("a kind a card type declares gives its label, then its text", () => {
  assert.equal(journalLineText({ owner: "card:1", kind: "question", text: "Une page ?", label: "Question au Directeur" }, FR_TONGUE), "Question au Directeur : Une page ?");
  assert.equal(journalLineText({ owner: "card:1", kind: "watch", text: "signalée à task-x-1, essai 2/2 (arrêtée depuis 14:30)" }, FR_TONGUE), "signalée à task-x-1, essai 2/2 (arrêtée depuis 14:30)");
  assert.equal(journalLineIcon({ kind: "watch" }), "i-lucide-bell-ring");
  assert.equal(journalLineText({ owner: "card:1", kind: "phase", text: "On code." }, FR_TONGUE), "phase : On code.");
  assert.equal(journalLineText({ kind: "phase", text: "On code." }, FR_TONGUE), "phase : On code.");
});

test("544:C9 a card's told line says the Director spoke to its handler, a board's one to its steward", () => {
  assert.equal(journalLineText({ owner: "card:1", kind: "told", text: "Où en es-tu ?" }, FR_TONGUE), "a dit au handler : Où en es-tu ?");
  assert.equal(journalLineText({ owner: "board:flux", kind: "told", text: "Où en es-tu ?" }, FR_TONGUE), "a dit au steward : Où en es-tu ?");
});

test("a board's line says what happened to the board, an empty definition included", () => {
  const says = (kind: string, text: string) => journalLineText({ owner: "board:flux", kind, text }, FR_TONGUE);
  assert.equal(says("created", "Flux"), "a enregistré le board « Flux »");
  assert.equal(says("defined", "+review -qa"), "a adopté une définition : états +review -qa");
  assert.equal(says("defined", ""), "a adopté une définition, sans changer ses états");
  assert.equal(says("told", "Où en est-on ?"), "a dit au steward : Où en est-on ?");
  assert.equal(says("note", "Deux cartes attendent."), "a noté : Deux cartes attendent.");
  assert.equal(says("rotation", "task-flux-1 : relève."), "a relevé un task steward : task-flux-1 : relève.");
  assert.equal(says("handover", "steward-flux : Deux cartes attendent."), "a passé la main à sa relève : steward-flux : Deux cartes attendent.");
});

test("568:C5 a board's lot line says the gesture on the lot, by its act, never « a noté »", () => {
  const says = (note: string) => journalLineText({ owner: "board:flux", kind: "lot", text: "1.9.0", note }, FR_TONGUE);
  assert.equal(says("created"), "a déclaré le lot 1.9.0");
  assert.equal(says("goal"), "a changé l'objectif du lot 1.9.0");
  assert.equal(says("landed"), "a fait atterrir le lot 1.9.0");
  assert.equal(says("opened"), "a rouvert le lot 1.9.0");
  assert.equal(says("removed"), "a retiré le lot 1.9.0");
  assert.equal(says(""), "a agi sur le lot 1.9.0");
});

test("a board's incident says who flagged what, on which card and for which cause, never « a noté »", () => {
  const says = (note: string, about: string) => journalLineText({ owner: "board:flux", kind: "incident", text: "La CI tombe.", note, about }, FR_TONGUE);
  assert.equal(says("env", "card:12"), "a signalé un incident (env) sur la carte 12 : La CI tombe.");
  assert.equal(says("env", ""), "a signalé un incident (env) : La CI tombe.");
  assert.equal(says("", "card:12"), "a signalé un incident sur la carte 12 : La CI tombe.");
  assert.equal(says("", ""), "a signalé un incident : La CI tombe.");
  assert.equal(journalLineIcon({ role: "flags", kind: "incident" }), "i-lucide-triangle-alert");
});

test("a line's icon is its role's, the generic dot never; a row without a role takes its kind's", () => {
  const roles = ["opens", "moves", "edits", "holds", "keeps", "attaches", "reports", "judges", "asks", "answers", "says", "hands", "flags", "closes"] as const;
  const icons = roles.map((role) => journalLineIcon({ role, kind: "x" }));
  assert.equal(new Set(icons).size, roles.length, "one icon per role");
  assert.ok(icons.every((i) => i !== "i-lucide-dot"));
  assert.equal(journalLineIcon({ role: "asks", kind: "question" }), journalLineIcon({ role: "asks", kind: "demand" }));
  assert.equal(journalLineIcon({ role: "judges", kind: "decision" }), "i-lucide-gavel");
  assert.equal(journalLineIcon({ kind: "renamed" }), "i-lucide-pencil-line");
  assert.equal(journalLineIcon({ kind: "theme" }), "i-lucide-tag");
  assert.equal(journalLineIcon({ kind: "lot" }), "i-lucide-package");
  assert.equal(journalLineIcon({ kind: "recap" }), "i-lucide-scroll-text");
  assert.equal(journalLineIcon({ kind: "whatever" }), "i-lucide-dot");
});

test("a line's owner is read from its place: its kind and its reference", () => {
  assert.deepEqual(journalOwner(line(1, "", { owner: "card:42" })), { kind: "card", ref: "42" });
  assert.deepEqual(journalOwner(line(1, "", { owner: "board:self" })), { kind: "board", ref: "self" });
});

test("a journal is read by day, the newest day first, each day made of episodes, the newest first", () => {
  const now = Date.parse("2026-11-09T10:17:00Z");
  const days = journalDays([line(1, "2026-11-07T14:02:00Z"), line(2, "2026-11-08T10:40:00Z"), line(3, "2026-11-09T09:05:00Z"), line(4, "2026-11-09T09:06:00Z")], now, "UTC", FR_TONGUE);
  assert.deepEqual(days.map((d) => [d.label, d.episodes.map((e) => e.lines.map((l) => l.id))]), [["Aujourd'hui", [[3, 4]]], ["Hier", [[2]]], ["samedi 7 novembre", [[1]]]]);
  assert.deepEqual(journalDays([], now, "UTC", FR_TONGUE), []);
});

test("a journal is cut at the reader's midnights: a line of 23:30Z falls on the next day in Paris", () => {
  const now = Date.parse("2026-11-08T09:00:00Z");
  const lines = [line(1, "2026-11-07T14:02:00Z"), line(2, "2026-11-07T23:30:00Z")];
  assert.deepEqual(journalDays(lines, now, "Europe/Paris", FR_TONGUE).map((d) => [d.day, d.label, d.episodes.length]), [["2026-11-08", "Aujourd'hui", 1], ["2026-11-07", "Hier", 1]]);
  assert.deepEqual(journalDays(lines, now, "UTC", FR_TONGUE).map((d) => [d.day, d.label, d.episodes.length]), [["2026-11-07", "Hier", 2]]);
});

const ids = (episodes: { lines: JournalLine[] }[]) => episodes.map((e) => e.lines.map((l) => l.id));

test("an episode is the lines of one owner and one side written 25 minutes apart at most, the same day", () => {
  const a = (id: number, at: string, more: Partial<JournalLine> = {}) => line(id, at, { actor: "id-1", actor_name: "card-1", ...more });
  assert.deepEqual(ids(journalEpisodes([a(1, "2026-11-09T10:00:00Z"), a(2, "2026-11-09T10:25:00Z"), a(3, "2026-11-09T10:51:00Z")], "UTC")), [[3], [1, 2]]);
  assert.deepEqual(ids(journalEpisodes([a(1, "2026-11-09T10:00:00Z"), a(2, "2026-11-09T10:25:00Z"), a(3, "2026-11-09T10:50:00Z")], "UTC")), [[1, 2, 3]]);
  const mixed = journalEpisodes([a(1, "2026-11-09T10:00:00Z"), line(2, "2026-11-09T10:01:00Z"), a(3, "2026-11-09T10:02:00Z")], "UTC");
  assert.deepEqual(ids(mixed), [[1, 3], [2]]);
  assert.deepEqual(mixed.map((e) => e.side), ["others", "director"]);
  assert.deepEqual(ids(journalEpisodes([a(1, "2026-11-09T10:00:00Z"), a(2, "2026-11-09T10:01:00Z", { owner: "card:2" })], "UTC")), [[2], [1]]);
  assert.deepEqual(ids(journalEpisodes([a(1, "2026-11-08T23:50:00Z"), a(2, "2026-11-09T00:10:00Z")], "UTC")), [[2], [1]]);
  assert.deepEqual(journalEpisodes([], "UTC"), []);
});

test("a line of a board is an episode of its own", () => {
  const b = (id: number, at: string) => line(id, at, { owner: "board:b", kind: "told", role: "says" });
  assert.deepEqual(ids(journalEpisodes([b(1, "2026-11-09T10:00:00Z"), b(2, "2026-11-09T10:01:00Z")], "UTC")), [[2], [1]]);
});

const trace = (id: number, more: Partial<JournalLine>) => line(id, `2026-11-09T10:0${id}:00Z`, { weight: "trace", ...more });
const deposit = (id: number, name: string, image = false) => trace(id, { kind: "artifact", role: "attaches", text: name, file: { name, label: "Capture", image } });
const progress = (id: number) => trace(id, { kind: "progress", role: "reports", text: "Plan validé." });
const episode = (lines: JournalLine[]) => journalEpisodes(lines, "UTC")[0]!;

test("a fold says its traces: the deposits and the « où en est la carte », the files put together by name with their versions", () => {
  const fold = journalFold(episode([deposit(1, "a.png", true), deposit(2, "b.md"), deposit(3, "a.png", true), progress(4), line(5, "2026-11-09T10:05:00Z", { kind: "decision", role: "judges" })]), FR_TONGUE);
  assert.equal(fold.summary, "3 dépôts · 1 « où en est la carte »");
  assert.deepEqual(fold.parts, ["3 dépôts", "1 « où en est la carte »"]);   // what a narrow line may break between, never inside
  assert.deepEqual(fold.files.map((f) => [f.name, f.image, f.versions.map((l) => l.id)]), [["a.png", true, [1, 3]], ["b.md", false, [2]]]);
  assert.equal(fold.files[0]!.latest.id, 3);
  assert.deepEqual(fold.progress.map((l) => l.id), [4]);
  assert.deepEqual(fold.items.map((i) => (i.type === "line" ? i.line.id : "replies")), [5]);
  assert.equal(fold.thin, false);
  assert.equal(journalFold(episode([deposit(1, "a.png")]), FR_TONGUE).summary, "1 dépôt");
  assert.equal(journalFold(episode([progress(1), progress(2)]), FR_TONGUE).summary, "2 « où en est la carte »");
  assert.equal(journalFold(episode([trace(1, { kind: "recap", role: "keeps" })]), FR_TONGUE).summary, "1 autre trace");
});

test("an episode that holds only traces is a thin line; one with a fact is not", () => {
  assert.equal(journalFold(episode([deposit(1, "a.png"), progress(2)]), FR_TONGUE).thin, true);
  assert.equal(journalFold(episode([deposit(1, "a.png"), line(2, "2026-11-09T10:02:00Z")]), FR_TONGUE).thin, false);
  assert.equal(journalFold(episode([line(1, "2026-11-09T10:01:00Z")]), FR_TONGUE).summary, "");
});

test("the replies of an episode are grouped: the first three, then « et N autres »", () => {
  const reply = (id: number) => line(id, `2026-11-09T10:0${id}:00Z`, { kind: "reply", role: "answers", text: `r${id}` });
  const fold = journalFold(episode([line(1, "2026-11-09T10:01:00Z", { kind: "question", role: "asks" }), reply(2), reply(3), reply(4), reply(5), reply(6)]), FR_TONGUE);
  assert.equal(fold.items.length, 2);
  const group = fold.items[1]!;
  assert.equal(group.type, "replies");
  if (group.type === "replies") { assert.deepEqual(group.shown.map((l) => l.id), [2, 3, 4]); assert.equal(group.rest, 2); assert.deepEqual(group.more.map((l) => l.id), [5, 6]); }
  const few = journalFold(episode([reply(1), reply(2)]), FR_TONGUE).items[0]!;
  assert.ok(few.type === "replies" && few.rest === 0 && few.shown.length === 2 && few.more.length === 0);
});

test("an episode's pastille: green for a verdict, red for a return, dark for an end, rose for the Director or a question, dashed for a board, the state's colour for a move", () => {
  const tone = (l: JournalLine) => journalEpisodeTone(episode([l]));
  const at = "2026-11-09T10:01:00Z";
  assert.equal(tone(line(1, at, { role: "judges", tone: "green" })), "ok");
  assert.equal(tone(line(1, at, { role: "judges", tone: "not_green" })), "bad");
  assert.equal(tone(line(1, at, { actor: "id-1", role: "closes", kind: "closing" })), "end");
  assert.equal(tone(line(1, at, { actor: "id-1", role: "moves", state_rank: 4, state_ranks: 5, state_end: "success" })), "end");
  assert.equal(tone(line(1, at, { actor: "id-1", role: "asks", kind: "question" })), "director");
  assert.equal(tone(line(1, at, { role: "says" })), "director");
  assert.equal(tone(line(1, at, { actor: "id-1", owner: "board:b", role: "says" })), "board");
  assert.equal(tone(line(1, at, { actor: "id-1", role: "moves" })), "state");
  assert.equal(tone(line(1, at, { actor: "id-1", role: "edits" })), "");
});

test("an episode's pastille has an icon by what it is, and a step for the colour of the state it ends at", () => {
  const at = "2026-11-09T10:01:00Z";
  const ep = (l: JournalLine) => episode([l]);
  assert.equal(journalEpisodeIcon(ep(line(1, at, { role: "judges", tone: "green" }))), "i-lucide-check");
  assert.equal(journalEpisodeIcon(ep(line(1, at, { role: "judges", tone: "not_green" }))), "i-lucide-x");
  assert.equal(journalEpisodeIcon(ep(line(1, at, { actor: "id-1", role: "closes" }))), "i-lucide-flag");
  assert.equal(journalEpisodeIcon(ep(line(1, at, { actor: "id-1", role: "asks" }))), "i-lucide-message-circle-question");
  assert.equal(journalEpisodeIcon(ep(line(1, at, { role: "says" }))), "i-lucide-message-circle-reply");
  assert.equal(journalEpisodeIcon(ep(line(1, at, { actor: "id-1", role: "moves" }))), "i-lucide-milestone");
  assert.equal(journalEpisodeIcon(ep(line(1, at, { actor: "id-1", role: "edits" }))), journalLineIcon({ role: "edits", kind: "x" }));
  const moved = episode([line(1, "2026-11-09T10:01:00Z", { actor: "id-1", state_rank: 1, state_ranks: 6 }), line(2, "2026-11-09T10:02:00Z", { actor: "id-1", state_rank: 3, state_ranks: 6 })]);
  assert.equal(journalEpisodeStep(moved), 3);
  assert.equal(journalEpisodeStep(episode([line(1, at, { actor: "id-1", state_rank: -1, state_ranks: 0 })])), null);
});

test("a state's step runs 0 to 5 along its owner's course; an end state and a failure have their own", () => {
  const step = (rank: number, ranks: number, end: JournalLine["state_end"] = "") => journalStateStep({ state_rank: rank, state_ranks: ranks, state_end: end });
  assert.equal(step(0, 6), 0);
  assert.equal(step(5, 6), 5);
  assert.equal(step(2, 4), 3);
  assert.equal(step(0, 1), 0);
  assert.equal(step(-1, 6), null);
  assert.equal(step(0, 0), null);
  assert.equal(step(5, 6, "success"), "end");
  assert.equal(step(5, 6, "failure"), "closed");
});

test("pages merge by place: each line once, in the order of the places", () => {
  const a = { lines: [line(3, "t"), line(4, "t")] };
  const b = { lines: [line(1, "t"), line(2, "t"), line(3, "t")] };
  const c = { lines: [line(4, "t"), line(5, "t")] };
  assert.deepEqual(journalMerge([b, a, c]).map((l) => l.id), [1, 2, 3, 4, 5]);
  assert.deepEqual(journalMerge([c, a, b]).map((l) => l.id), [1, 2, 3, 4, 5]);
  assert.deepEqual(journalMerge([]), []);
});

test("a journal's read names its scope, whose lines, its state and the cursor", () => {
  assert.deepEqual(journalQuery("card:12", "all"), { scope: "card:12" });
  assert.deepEqual(journalQuery("*", "director"), { scope: "*", actor: "director" });
  assert.deepEqual(journalQuery("board:self", "all", {}, "build"), { scope: "board:self", state: "build" });
  assert.deepEqual(journalQuery("board:self", "director", { before: 40 }, "build"), { scope: "board:self", actor: "director", state: "build", before: 40 });
  assert.deepEqual(journalQuery("board:self", "all", {}, "build", ["incident"]), { scope: "board:self", state: "build", kind: ["incident"] });
  assert.deepEqual(journalQuery("board:self", "all", { before: 9 }, "", []), { scope: "board:self", before: 9 }, "no kind: no `kind` key");
  assert.deepEqual(journalQuery("*", "all", { after: 7 }), { scope: "*", after: 7 });
  assert.deepEqual(journalQuery("*", "all", { day: "2026-11-06" }), { scope: "*", day: "2026-11-06" });
});

const DIGEST = (more: Partial<JournalDigest> = {}): JournalDigest => ({
  days: [
    { day: "2026-11-09", hours: Array.from({ length: 24 }, (_, h) => (h === 9 ? 4 : 0)), facts: 3, traces: 1, roles: {}, moved: ["card:42", "card:7"], green: ["card:7"], not_green: ["card:42"],
      ended: [{ owner: "card:7", owner_name: "Sept", end: "success" }, { owner: "card:9", owner_name: "Neuf", end: "failure" }], waits: 2, longest: 7800 },
    { day: "2026-11-08", hours: Array(24).fill(0), facts: 0, traces: 0, roles: {}, moved: [], green: [], not_green: [], ended: [], waits: 0, longest: 0 },
  ],
  owners: [
    { owner: "card:42", owner_name: "Le tri", parent: "board:b", parent_name: "Boutique", waits: [{ owner: "card:42", owner_name: "Le tri", start: "2026-11-09T09:00:00Z", end: "2026-11-09T11:10:00Z", open: true, what: ["Validation"] }] },
    { owner: "card:7", owner_name: "Sept", parent: "board:b", parent_name: "Boutique", waits: [] },
  ],
  waiting_now: [{ owner: "card:42", owner_name: "Le tri", since: "2026-11-09T09:00:00Z", what: ["Validation"] }],
  ...more,
});

test("a day of the digest reads as the Director's glance: who moved, was judged, was delivered or closed, and where he was waited for", () => {
  const t = journalToday(DIGEST(), "2026-11-09");
  assert.deepEqual(t.moved, [{ owner: "card:42", name: "Le tri", board: "Boutique" }, { owner: "card:7", name: "Sept", board: "Boutique" }]);
  assert.deepEqual(t.green, [{ owner: "card:7", name: "Sept", board: "Boutique" }]);
  assert.deepEqual(t.notGreen, [{ owner: "card:42", name: "Le tri", board: "Boutique" }]);
  assert.deepEqual(t.delivered, [{ owner: "card:7", name: "Sept", board: "Boutique" }]);
  assert.deepEqual(t.closed, [{ owner: "card:9", name: "Neuf", board: "" }]);
  assert.deepEqual(t.waiting, [{ owner: "card:42", name: "Le tri", board: "Boutique", since: "2026-11-09T09:00:00Z", what: ["Validation"] }]);
  assert.equal(t.waits, 2);
  assert.equal(t.longest, 7800);
  assert.equal(t.lines, 4);
});

test("a day the digest does not hold is an empty glance, and the waits open now stay", () => {
  const t = journalToday(DIGEST(), "2026-11-10");
  assert.deepEqual([t.moved, t.green, t.notGreen, t.delivered, t.closed, t.waits, t.longest, t.lines], [[], [], [], [], [], 0, 0, 0]);
  assert.equal(t.waiting.length, 1);
});

test("a duration is said in days, hours and minutes, the two largest at most", () => {
  assert.equal(journalDuration(20, FR_TONGUE), "moins d'une minute");
  assert.equal(journalDuration(40 * 60, FR_TONGUE), "40 min");
  assert.equal(journalDuration(2 * 3600 + 10 * 60, FR_TONGUE), "2 h 10");
  assert.equal(journalDuration(3 * 3600, FR_TONGUE), "3 h");
  assert.equal(journalDuration(26 * 3600, FR_TONGUE), "1 j 2 h");
  assert.equal(journalDuration(2 * 86_400, FR_TONGUE), "2 j");
});

test("an hour's intensity is 0 for none, then 1 to 4 against the busiest hour", () => {
  assert.equal(journalIntensity(0, 10), 0);
  assert.equal(journalIntensity(1, 100), 1);
  assert.equal(journalIntensity(10, 10), 4);
  assert.ok(journalIntensity(4, 10) > journalIntensity(1, 10));
  assert.equal(journalIntensity(3, 0), 0);
});

test("the waits of the digest are kept by owner, and an episode holds those that began on one of its lines", () => {
  const waits = journalWaits(DIGEST());
  assert.equal(waits.get("card:42")!.length, 1);
  assert.equal(waits.get("card:7"), undefined);
  const opens = line(5, "2026-11-09T09:00:00Z", { owner: "card:42", kind: "artifact", role: "attaches", weight: "trace" });
  const other = line(6, "2026-11-09T09:20:00Z", { owner: "card:42" });
  const [e] = journalEpisodes([opens, other], "UTC");
  assert.deepEqual(journalEpisodeWaits(e!, waits.get("card:42")).map((w) => w.start), ["2026-11-09T09:00:00Z"]);
  const [late] = journalEpisodes([line(9, "2026-11-09T10:00:00Z", { owner: "card:42" })], "UTC");
  assert.deepEqual(journalEpisodeWaits(late!, waits.get("card:42")), []);
  assert.deepEqual(journalEpisodeWaits(late!, undefined), []);
});

test("the day is the UTC one, whatever the machine's zone", () => {
  assert.equal(journalUtcDay(Date.parse("2026-11-09T23:59:59Z")), "2026-11-09");
  assert.equal(journalUtcDay(Date.parse("2026-11-10T00:00:00Z")), "2026-11-10");
});

test("647:C9 the line of an abandoned lot says so, never « a rouvert »", () => {
  assert.equal(journalLineText({ owner: "board:flux", kind: "lot", text: "1.9.0", note: "abandoned" }, FR_TONGUE), "a abandonné le lot 1.9.0");
});

test("UX 92: a journal's filter is read from the address by its word, and written back by the kinds it keeps", () => {
  assert.equal(journalFilter("states"), "states");
  assert.deepEqual(["autre", "toString", undefined, ["states"]].map(journalFilter), ["", "", "", ""]);
  assert.deepEqual(Object.values(JOURNAL_FILTERS).map((kinds) => journalFilterOf(kinds)), ["incidents", "states", "verdicts"]);
  assert.equal(journalFilterOf([]), "");
});

test("665:C4 the line of a renamed lot reads both names, in both languages", () => {
  const line = { owner: "board:flux", kind: "lot", text: "1.9.1 → 1.10.0", note: "renamed" };
  assert.equal(journalLineText(line, FR_TONGUE), "a renommé le lot 1.9.1 → 1.10.0");
  assert.equal(journalLineText(line, EN_TONGUE), "renamed the lot 1.9.1 → 1.10.0");
});
