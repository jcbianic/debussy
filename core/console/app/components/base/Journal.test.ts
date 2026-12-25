import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { idling } from "../../../test/idle.ts";
import { mount } from "../../../test/mount.ts";
import { h, nextTick, ref } from "vue";
import { listsDrawnTo } from "../../utils/fromTop.ts";
import type { JournalDigest, JournalLine } from "../../utils/journal.ts";
import Journal from "./Journal.vue";

const NOW = Date.parse("2026-11-09T10:17:00Z");
const line = (id: number, at: string, more: Partial<JournalLine> = {}): JournalLine => ({
  id, at, actor: "id-1", actor_name: "card-42", owner: "card:42", owner_name: "Le tri", parent: "board:self", parent_name: "", kind: "state", text: "build", note: "", to: 0,
  label: "", weight: "fact", role: "moves", tone: "", state: "build", state_label: "Construction", state_rank: 1, state_ranks: 3, state_end: "", file: null, files: [], about: "", player: "", player_name: "", has_face: false, ...more,
});
const LINES = [
  line(1, "2026-11-08T10:40:00Z", { kind: "artifact", role: "attaches", weight: "trace", text: "demo.gif", file: { name: "demo.gif", label: "La démo", image: true, url: "", form: "file" } }),
  line(2, "2026-11-08T11:30:00Z", { actor: "director", actor_name: "director", kind: "decision", role: "judges", tone: "not_green", text: "Validation : Corriger", note: "La colonne déborde." }),
  line(3, "2026-11-09T09:06:00Z", { text: "validation", state: "validation", state_label: "À valider" }),
];
const BOARD_LINE = line(4, "2026-11-09T09:30:00Z", { actor: "director", actor_name: "director", owner: "board:flux", owner_name: "Le flux", parent: "", parent_name: "", kind: "told", role: "says", text: "Où en est le flux ?", state: "", state_label: "", state_rank: -1, state_ranks: 0 });
const DECLARED = line(5, "2026-11-09T09:40:00Z", { kind: "question", role: "asks", label: "Question au Directeur", text: "Une page ?", state: "", state_label: "" });

const find1 = (find: (s: string) => Element | null, s: string) => find(s) as HTMLElement;

test("a journal is drawn by day, the newest first, in episodes: each fact with who wrote it, what, and the state it was at", async () => {
  const { findAll } = await mount(Journal, { lines: LINES, clock: () => NOW, scope: "card:42", fileTo: (l: JournalLine) => `/files/42/${l.id}` });
  assert.deepEqual(findAll("[data-test=journal-day] h3").map((h) => h.textContent), ["Aujourd'hui", "Hier"]);
  assert.equal(findAll("[data-test=journal-episode]").length, 3);
  const items = findAll("li.journal-line");
  assert.deepEqual(items.map((li) => li.getAttribute("data-kind")), ["state", "decision"]);
  assert.match(items[0]!.textContent!, /^card-42 a passé la carte à À valider.*À valider/);
  assert.equal(items[1]!.getAttribute("data-director"), "true");
  assert.match(items[1]!.textContent!, /a décidé : Validation : Corriger\s*renvoyée au handler/);
  assert.equal(items[1]!.querySelector("blockquote")!.textContent, "La colonne déborde.");
  assert.equal(findAll("[data-test=journal-owner]").length, 0);
});

test("the traces of an episode are folded, and a click opens them; no image is asked while it is closed", async () => {
  const { find, findAll } = await mount(Journal, { lines: [LINES[0]!], clock: () => NOW, scope: "card:42", fileTo: (l: JournalLine) => `/files/42/${l.id}` });
  const fold = find1(find, "[data-test=journal-fold]");
  assert.match(fold.textContent!, /1 dépôt/);
  assert.equal(findAll("img").length, 0);
  assert.equal(findAll("li.journal-line").length, 0);
  (fold.querySelector("button") as HTMLButtonElement).click();
  await nextTick();
  const img = find("img") as HTMLImageElement;
  assert.equal(img.getAttribute("src"), "/files/42/1");
  assert.equal(img.getAttribute("loading"), "lazy");
  assert.match(find1(find, "[data-test=journal-fold]").textContent!, /demo\.gif/);
  (find1(find, "[data-test=journal-fold]").querySelector("button") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(findAll("img").length, 0);
});

test("« Tout déplier » opens every fold, and says it can close them again", async () => {
  const other = line(6, "2026-11-09T09:50:00Z", { owner: "card:43", owner_name: "Autre", kind: "progress", role: "reports", weight: "trace", text: "Plan validé." });
  const { find, findAll } = await mount(Journal, { lines: [LINES[0]!, other], clock: () => NOW, scope: "*", fileTo: (l: JournalLine) => `/files/${l.id}` });
  const all = () => findAll("button").find((b) => /Tout (dé|re)plier/.test(b.textContent!)) as HTMLButtonElement;
  assert.equal(all().textContent!.trim(), "Tout déplier");
  all().click();
  await nextTick();
  assert.equal(findAll("img").length, 1);
  assert.match(find1(find, "[data-test=journal]").textContent!, /Plan validé\./);
  assert.equal(all().textContent!.trim(), "Tout replier");
});

test("an episode that has no trace has no fold and no « Tout déplier »", async () => {
  const { find, findAll } = await mount(Journal, { lines: [LINES[2]!], clock: () => NOW, scope: "card:42" });
  assert.equal(findAll("[data-test=journal-fold]").length, 0);
  assert.ok(!/Tout déplier/.test(find1(find, "[data-test=journal]").textContent!));
});

test("the state is a pastille coloured by its step, with its label; an end state and a failure have their own", async () => {
  const done = line(7, "2026-11-09T09:20:00Z", { owner: "card:44", state: "done", state_label: "Livrée", state_rank: 5, state_ranks: 6, state_end: "success" });
  const { findAll } = await mount(Journal, { lines: [LINES[2]!, done], clock: () => NOW, scope: "*" });
  const pills = findAll(".journal-line__state");
  assert.deepEqual(pills.map((p) => p.textContent!.trim()), ["Livrée", "À valider"]);
  assert.deepEqual(pills.map((p) => p.querySelector("[data-step]")!.getAttribute("data-step")), ["end", "3"]);
});

test("an episode's owner is named once, as a header, unless the page hides it (`owner`)", async () => {
  const two = [LINES[2]!, line(8, "2026-11-09T09:07:00Z", { text: "validation" })];
  const { findAll, set } = await mount(Journal, { lines: two, clock: () => NOW, scope: "board:self", lineTo: () => "/boards/self/cards/42" });
  assert.deepEqual(findAll("[data-test=journal-owner]").map((n) => n.textContent), ["n° 42 · Le tri"]);
  await set({ owner: false });
  assert.equal(findAll("[data-test=journal-owner]").length, 0);
});

test("a page puts its own filters in the slot, beside the choice of whose lines", async () => {
  const { find } = await mount(Journal, { lines: LINES, clock: () => NOW, scope: "*" }, { filters: () => h("select", { "data-test": "mine" }) });
  assert.ok(find("[data-test=journal] [data-test=mine]"));
  assert.equal(find("form"), null);
});

test("on another scope, a card's line names its card and a board's its board; each leads where the page says, or nowhere", async () => {
  const { find, findAll } = await mount(Journal, { lines: [LINES[2]!, BOARD_LINE], clock: () => NOW, scope: "board:self", lineTo: (l: JournalLine) => (l.owner.startsWith("card:") ? `/boards/self/cards/42` : "") });
  const names = findAll("[data-test=journal-owner]");
  assert.deepEqual(names.map((n) => n.textContent), ["Le flux", "n° 42 · Le tri"]);
  assert.equal(names[0]!.getAttribute("href"), null);
  assert.equal(names[1]!.getAttribute("href"), "/boards/self/cards/42");
  assert.match(find1(find, "[data-test=journal]").textContent!, /director a dit au steward : Où en est le flux \?/);
});

test("a line of the scope's own owner does not name it", async () => {
  const { findAll } = await mount(Journal, { lines: [BOARD_LINE], clock: () => NOW, scope: "board:flux" });
  assert.equal(findAll("[data-test=journal-owner]").length, 0);
});

test("a line has the icon of its role, and a kind its card type declares shows its label", async () => {
  const { findAll } = await mount(Journal, { lines: [LINES[1]!, BOARD_LINE, DECLARED], clock: () => NOW, scope: "*" });
  const items = findAll("li.journal-line");
  assert.deepEqual(items.map((li) => li.getAttribute("data-role")), ["asks", "says", "judges"]);
  assert.match(items[0]!.textContent!, /card-42 Question au Directeur : Une page \?/);
  assert.ok(items.every((li) => !li.innerHTML.includes("i-lucide-dot")));
});

test("a journal says when nothing is written, asks for older lines while there are, and passes on whose lines to show", async () => {
  const { find, findAll, emitted, set } = await mount(Journal, { lines: [], clock: () => NOW, scope: "*", empty: "Aucune ligne." });
  assert.match(find("[data-test=journal]")!.textContent!, /Aucune ligne\./);
  assert.equal(find("[data-test=journal-older]"), null);
  await set({ lines: LINES, more: true });
  (find("[data-test=journal-older]") as HTMLButtonElement).click();
  assert.equal(emitted.older?.length, 1);
  (findAll("button").find((b) => b.textContent === "Le Directeur") as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:who"]?.at(-1), ["director"]);
  await set({ lines: [], who: "director" });
  assert.match(find("[data-test=journal]")!.textContent!, /Le Directeur n'a rien écrit ici\./);
});

test("an episode has its time (its last line's, and « dès » its first when they are two minutes apart or more) and a pastille with an icon", async () => {
  const two = [line(8, "2026-11-09T09:04:00Z", { actor: "id-1", text: "build" }), LINES[2]!];
  const { find, findAll } = await mount(Journal, { lines: two, clock: () => NOW, scope: "card:42" });
  assert.equal(findAll("[data-test=journal-episode]").length, 1);
  assert.match(find1(find, ".journal-episode__time").textContent!, /10:06\s*dès 10:04/);
  const pastille = find1(find, ".journal-episode__pastille");
  assert.equal(pastille.getAttribute("data-tone"), "state");
  assert.equal(pastille.getAttribute("data-step"), "3");
  assert.ok(pastille.querySelector("[class*=i-lucide-milestone]") ?? pastille.innerHTML.includes("milestone"));
  const { find: f2 } = await mount(Journal, { lines: [LINES[2]!], clock: () => NOW, scope: "card:42" });
  assert.doesNotMatch(f2(".journal-episode__time")!.textContent!, /dès/);
});

test("the replies past the first three are one click away", async () => {
  const reply = (id: number) => line(id, `2026-11-09T09:1${id}:00Z`, { actor: "director", kind: "reply", role: "answers", text: `r${id}`, state: "", state_label: "" });
  const { findAll } = await mount(Journal, { lines: [1, 2, 3, 4, 5].map(reply), clock: () => NOW, scope: "card:42" });
  assert.equal(findAll("li.journal-line").length, 3);
  const more = findAll("button").find((b) => /et 2 autres/.test(b.textContent!)) as HTMLButtonElement;
  more.click();
  await nextTick();
  assert.equal(findAll("li.journal-line").length, 5);
  assert.ok(!findAll("button").some((b) => /et 2 autres/.test(b.textContent!)));
});

test("a fold's summary is drawn in parts that never break inside, so a narrow line cuts between them", async () => {
  const progress = line(6, "2026-11-08T10:45:00Z", { kind: "progress", role: "reports", weight: "trace", text: "Plan validé." });
  const { find, findAll } = await mount(Journal, { lines: [LINES[0]!, progress], clock: () => NOW, scope: "card:42", owner: false });
  assert.deepEqual(findAll("[data-test=journal-fold] .journal-fold__part").map((p) => p.textContent), ["1 dépôt", "1 « où en est la carte »"]);
  assert.match(find1(find, "[data-test=journal-fold] button").textContent!, /1 dépôt\s*·\s*1 « où en est la carte »/);
});

test("an episode shows its hour once: its lines and its fold carry none", async () => {
  const progress = line(6, "2026-11-09T09:08:00Z", { kind: "progress", role: "reports", weight: "trace", text: "Plan validé." });
  const { findAll } = await mount(Journal, { lines: [LINES[2]!, line(8, "2026-11-09T09:07:00Z", { text: "validation" }), progress], clock: () => NOW, scope: "card:42" });
  assert.equal(findAll("[data-test=journal-episode]").length, 1);
  assert.equal(findAll("[data-test=journal-episode] time").length, 1);
});

const DIGEST: JournalDigest = {
  days: [{ day: "2026-11-09", hours: Array.from({ length: 24 }, (_, h) => (h === 9 ? 3 : 0)), facts: 3, traces: 0, roles: {}, moved: ["card:42"], green: [], not_green: [], ended: [], waits: 1, longest: 600 }],
  owners: [{ owner: "card:42", owner_name: "Le tri", parent: "board:self", parent_name: "", waits: [
    { owner: "card:42", owner_name: "Le tri", start: "2026-11-09T09:40:00Z", end: "2026-11-09T10:17:00Z", open: true, what: ["Une page ?"] },
    { owner: "card:42", owner_name: "Le tri", start: "2026-11-08T11:30:00Z", end: "2026-11-08T12:10:00Z", open: false, what: ["Validation"] },
  ] }],
  waiting_now: [{ owner: "card:42", owner_name: "Le tri", since: "2026-11-09T09:40:00Z", what: ["Une page ?"] }],
};

test("an episode that holds the start of a wait on the Director is ringed in pink and says since when, or for how long it did", async () => {
  const closed = line(2, "2026-11-08T11:30:00Z", { kind: "question", role: "asks", label: "Question", text: "Validation ?", state: "", state_label: "" });
  const { findAll } = await mount(Journal, { lines: [closed, LINES[2]!, DECLARED], clock: () => NOW, scope: "card:42", digest: DIGEST });
  const eps = findAll("[data-test=journal-episode]");
  const marks = eps.map((e) => e.getAttribute("data-wait"));
  assert.deepEqual(marks, ["open", null, "past"]);
  assert.match(eps[0]!.querySelector("[data-test=journal-wait]")!.textContent!, /vous attend depuis 37 min/);
  assert.match(eps[2]!.querySelector("[data-test=journal-wait]")!.textContent!, /vous a attendu 40 min/);
  assert.equal(eps[1]!.querySelector("[data-test=journal-wait]"), null);
});

test("without a digest, or for another owner, no episode is marked", async () => {
  const { findAll, set } = await mount(Journal, { lines: [DECLARED], clock: () => NOW, scope: "card:42" });
  assert.equal(findAll("[data-test=journal-wait]").length, 0);
  await set({ digest: { ...DIGEST, owners: [{ ...DIGEST.owners[0]!, owner: "card:99" }] } });
  assert.equal(findAll("[data-test=journal-wait]").length, 0);
});

test("a day's header takes the band of its hours and its facts from the digest, when it has them", async () => {
  const { findAll, set } = await mount(Journal, { lines: LINES, clock: () => NOW, scope: "card:42", digest: DIGEST });
  const days = findAll("[data-test=journal-day]");
  assert.equal(days[0]!.getAttribute("data-day"), "2026-11-09");
  assert.equal(days[0]!.querySelectorAll("header .journal-heat i").length, 24);
  assert.match(days[0]!.querySelector("header .journal-facts")!.textContent!, /1 a bougé/);
  assert.equal(days[1]!.querySelector("header .journal-heat"), null);
  await set({ digest: undefined });
  assert.equal(findAll("header .journal-heat").length, 0);
});

test("a line written with files links each one by the page's address, an image drawn as one", async () => {
  const created = line(9, "2026-11-09T09:00:00Z", { kind: "created", text: "Une carte", files: [{ name: "0a1b2c3d4e5f-photo.png", label: "", image: true, url: "", form: "file" }, { name: "6f7e8d9c0b1a-notes.txt", label: "", image: false, url: "", form: "file" }] });
  const { findAll } = await mount(Journal, { lines: [created], clock: () => NOW, scope: "card:42", attachmentTo: (l: JournalLine, f: { name: string }) => `/api/cards/42/files/${f.name}` });
  const links = findAll("[data-test=line-file]") as HTMLAnchorElement[];
  assert.deepEqual(links.map((a) => a.getAttribute("href")), ["/api/cards/42/files/0a1b2c3d4e5f-photo.png", "/api/cards/42/files/6f7e8d9c0b1a-notes.txt"]);
  assert.deepEqual(links.map((a) => a.textContent!.trim()), ["photo.png", "notes.txt"]);
  assert.deepEqual(findAll("[data-test=line-file] img").map((i) => i.getAttribute("src")), ["/api/cards/42/files/0a1b2c3d4e5f-photo.png"]);
});

const sheet = (name: string) => readFileSync(new URL(`../../assets/css/components/${name}`, import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rule = (css: string, selector: string) => css.match(new RegExp(`^${selector.replace(/[.[\]()$^*+?|]/g, "\\$&")}\\s*\\{([^}]*)\\}`, "m"))?.[1] ?? "";

test("a day's header and a jump's target sit under the header's real bottom, the compact dock only as a fallback; the rail and the card page keep their own", () => {
  const journal = sheet("journal.css");
  const under = "var(--sk-journal-top, var(--sk-head-bottom, var(--sk-dock-compact)))";
  assert.ok(rule(journal, ".journal__dayhead").includes(`top: ${under}`));
  assert.ok(rule(journal, ".journal__day").includes(`scroll-margin-top: ${under}`));
  assert.match(rule(journal, ".page__rail .journal"), /--sk-journal-top:\s*var\(--sk-head-h\)/);
  assert.match(rule(sheet("card.css"), ".card-dash .journal"), /--sk-journal-top:\s*var\(--sk-dock-compact\)/);
});

test("a card's panel that scrolls by itself holds a day's header at its own top edge, and the compact dock again where the page scrolls", () => {
  const card = sheet("card.css");
  assert.match(card, /\.card-split\[data-fill\] \.card-panel \.journal \{ --sk-journal-top: 0px; \}/);
  assert.match(card, /\.card-split\[data-fill\]:not\(\[data-talk\]\) \.card-panel \.journal \{ --sk-journal-top: var\(--sk-dock-compact\); \}/);
});

test("the journal rests: a tick of the page's clock within the day draws nothing again; the next day renames its days", async () => {
  const at = ref(NOW);
  const { findAll, updates } = await mount(Journal, { lines: LINES, clock: () => at.value, scope: "*", fileTo: (l: JournalLine) => `/files/${l.id}` });
  updates();
  at.value += 60_000;
  await nextTick();
  assert.deepEqual(updates(), {});
  at.value = Date.parse("2026-11-10T08:00:00Z");
  await nextTick();
  assert.deepEqual([Object.keys(updates()), findAll("[data-test=journal-day] h3").map((h) => h.textContent)], [["Journal"], ["Hier", "dimanche 8 novembre"]]);
});

test("without a line yet, a journal says it is being read, and that it is empty only once it is", async () => {
  const { find, set } = await mount(Journal, { lines: [], clock: () => NOW, scope: "card:42", busy: true });
  assert.match(find("[data-test=journal]")!.textContent!, /Lecture du journal…/);
  await set({ busy: false });
  assert.doesNotMatch(find("[data-test=journal]")!.textContent!, /Lecture du journal…/);
});

/** A card's line each, so an episode each, `n` of them a minute apart, the newest last. */
const many = (n: number) => Array.from({ length: n }, (_, i) => line(i + 1, new Date(NOW - (n - i) * 60_000).toISOString(), { owner: `card:${i + 1}`, ...(i % 2 ? {} : { kind: "progress", role: "reports", weight: "trace", text: `Étape ${i + 1}.` }) }));

test("a long journal is drawn from its newest episodes, the others after; « Tout déplier » opens those not drawn yet too", async (t) => {
  idling(t);
  const { find, findAll } = await mount(Journal, { lines: many(60), clock: () => NOW, scope: "*" });
  const drawn = () => findAll("[data-test=journal-episode]").length;
  assert.deepEqual([drawn(), findAll("[data-test=journal-owner]")[0]!.textContent], [24, "n° 60 · Le tri"]);
  (findAll("button").find((b) => /Tout déplier/.test(b.textContent!)) as HTMLButtonElement).click();
  await listsDrawnTo();
  assert.equal(drawn(), 60);
  assert.match(find1(find, "[data-test=journal]").textContent!, /Étape 1\./);
  assert.ok(findAll("button").some((b) => /Tout replier/.test(b.textContent!)));
});

test("a line that comes, and the digest once it answers, draw again the episodes they change alone", async () => {
  const lines = many(12);
  const { findAll, set, updates } = await mount(Journal, { lines, clock: () => NOW, scope: "*" });
  const again = () => { const { "?": _page, ...journal } = updates(); return journal; };
  again();
  await set({ lines: [...lines, line(13, new Date(NOW).toISOString(), { owner: "card:12" })] });
  assert.deepEqual(again(), { Journal: 1, JournalEpisode: 1 });
  const wait = { owner: "card:4", owner_name: "Le tri", start: lines[3]!.at, end: "", open: true, what: [] };
  await set({ digest: { ...DIGEST, owners: [{ ...DIGEST.owners[0]!, owner: "card:4", waits: [wait] }] } });
  assert.deepEqual([again(), findAll("[data-test=journal-wait]").length], [{ Journal: 1, JournalEpisode: 1 }, 1]);
});
