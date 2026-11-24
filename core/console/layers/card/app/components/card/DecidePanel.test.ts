import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { AWAITED, detail, QUESTIONS_DONE } from "../../../test/fixtures.ts";
import DecidePanel from "./DecidePanel.vue";

const framing = { ...AWAITED.deposits[0]!, id: 5, type: "framing", name: "cadrage.md" };
const awaiting = detail({ awaited: [{ ...AWAITED, id: "framing", label: "Verdict de cadrage", on: ["framing"], deposits: [framing] }] });
const answers = QUESTIONS_DONE.versions[0]!.deposits[0]!.questions;
const piece = (deposit: typeof framing, aimed = false, version = 1, shows = "markdown" as "markdown" | "text" | "image" | "video" | "prototype" | "link", images: (typeof framing)[] = []) => ({ deposit, version, aimed, shows, images });
const base = { open: true, detail: awaiting, pieces: [piece(framing, true)], texts: { 5: "# Le cadrage\n\nTrier par activité." }, answers, left: 0, busy: false, failure: "" };
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("the panel is the card's: its title, its board and number, and a way to its page", async () => {
  const { find } = await mount(DecidePanel, base);
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Le tri");
  assert.equal(find("[data-description]")!.textContent, "Self · n° 1");
  assert.equal(find("[data-test=card-decide-page]")!.getAttribute("href"), "/cards/1");
});

test("above the verdict, the piece it is taken on, read as markdown", async () => {
  const { find } = await mount(DecidePanel, base);
  const shown = find("[data-test=card-decide-piece]")!;
  assert.equal(text(shown.querySelector("[data-test=card-decide-piece-name]")), "cadrage.md");
  assert.match(text(shown.querySelector(".md"))!, /Trier par activité\./);   // formatted, not its source
});

test("with a piece and answers, two tabs: the piece first, the answers on a click, the verdict still there", async () => {
  const { find, findAll } = await mount(DecidePanel, base);
  const tabs = findAll("[data-test=card-decide-tabs] button");
  assert.deepEqual(tabs.map((t) => text(t)), ["cadrage.md Objet du verdict", "Réponses"]);
  assert.equal(tabs[0]!.getAttribute("aria-pressed"), "true");
  assert.equal(find("[data-test=card-decide-read] [data-test=card-decide-piece]") !== null, true);
  assert.equal(findAll("[data-test^=card-answered-]").length, 0);
  (tabs[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(findAll("[data-test=card-decide-read] [data-test^=card-answered-]").length, 2);
  assert.equal(find("[data-test=card-decide-piece]"), null);
  assert.equal(find("[data-test=card-decide-foot] [data-test=card-decisions]") !== null, true);
});

test("a single piece with no answers has no tab bar", async () => {
  const { find } = await mount(DecidePanel, { ...base, answers: [] });
  assert.equal(find("[data-test=card-decide-tabs]"), null);
  assert.match(text(find("[data-test=card-decide-read] .md"))!, /Trier par activité\./);
});

test("two pieces: a click on the second tab shows the second piece", async () => {
  const plan = { ...framing, id: 6, type: "plan", name: "plan.md" };
  const { find, findAll } = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(framing, true), piece(plan)], texts: { 5: "# Le cadrage", 6: "# Le plan" } });
  assert.equal(text(find("[data-test=card-decide-piece-name]")), "cadrage.md");
  (findAll("[data-test=card-decide-tabs] button")[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(text(find("[data-test=card-decide-piece-name]")), "plan.md");
  assert.match(text(find("[data-test=card-decide-read] .md"))!, /Le plan/);
});

test("another card brings the panel back to its first tab", async () => {
  const { find, findAll, set } = await mount(DecidePanel, base);
  (findAll("[data-test=card-decide-tabs] button")[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(find("[data-test=card-decide-piece]"), null);
  await set({ detail: detail({ card: { ...awaiting.card, id: 2 }, awaited: awaiting.awaited }) });
  assert.equal(find("[data-test=card-decide-piece]") !== null, true);
});

test("the verdict, its failure, « Carte suivante » and the notice stand in the foot, outside the reading zone", async () => {
  const { find } = await mount(DecidePanel, { ...base, left: 1, failure: "non" });
  for (const t of ["card-decisions", "card-decide-failure", "card-decide-next"]) {
    assert.equal(find(`[data-test=card-decide-foot] [data-test=${t}]`) !== null, true, t);
    assert.equal(find(`[data-test=card-decide-read] [data-test=${t}]`), null, t);
  }
  const done = detail({ awaited: [] });
  const m = await mount(DecidePanel, { ...base, detail: done, pieces: [], answers: [] });
  assert.equal(m.find("[data-test=card-decide-foot] [data-test=card-decide-nothing]") !== null, true);
});

test("a verdict chosen goes up with the card's decision and option", async () => {
  const { find, emitted } = await mount(DecidePanel, base);
  (find("[data-test=card-option-framing-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide, [[{ decision: "framing", option: "ok", note: "" }]]);
});

test("the note's field is in the foot as soon as the panel opens", async () => {
  const { find } = await mount(DecidePanel, base);
  assert.ok(find("[data-test=card-decide-foot] [data-test=card-note-framing]"));
});

test("a note written on one card is gone when the panel passes to another", async () => {
  const { find, set } = await mount(DecidePanel, base);
  const area = find("[data-test=card-note-framing]") as HTMLTextAreaElement;
  area.value = "Pour la carte 1.";
  area.dispatchEvent(new Event("input", { bubbles: true }));
  await new Promise((r) => setTimeout(r));
  assert.equal((find("[data-test=card-note-framing]") as HTMLTextAreaElement).value, "Pour la carte 1.");
  await set({ detail: detail({ card: { ...awaiting.card, id: 2 }, awaited: awaiting.awaited }) });
  await new Promise((r) => setTimeout(r));
  assert.equal((find("[data-test=card-note-framing]") as HTMLTextAreaElement).value, "");
});

test("a verdict already taken says so, with no options", async () => {
  const done = detail({ awaited: [], decisions: [{ id: 6, decision: "framing", option: "go", text: "Verdict de cadrage : Go", green: true, note: "", at: "2026-11-19T12:50:31Z", actor: "director", actor_name: "director" }] });
  const { find } = await mount(DecidePanel, { ...base, detail: done, pieces: [], answers: [] });
  assert.equal(text(find("[data-test=card-decide-nothing]")), "Déjà tranchée : Go, 12:50");
  assert.equal(find("[data-test=card-decisions]"), null);
});

test("a card whose handler owes a deposit offers nothing to decide, and says what it owes", async () => {
  const due = detail({ awaited: [], activity: { ...detail().activity, word: "idle", waits_for: "handler", waits_on: "redéposer « Le cadrage »" } });
  const { find } = await mount(DecidePanel, { ...base, detail: due, pieces: [], answers: [] });
  assert.equal(text(find("[data-test=card-decide-nothing]")), "Rien à trancher : son handler doit redéposer « Le cadrage »");
  assert.equal(find("[data-test=card-decisions]"), null);
});

test("a verdict that fails says why, in red, once", async () => {
  const { find, findAll } = await mount(DecidePanel, { ...base, failure: "le verdict est déjà pris" });
  assert.equal(text(find("[data-test=card-decide-failure]")), "le verdict est déjà pris");
  assert.equal(findAll("[data-tone=bad]").length, 1);
});

test("« Carte suivante » says how many are left, and asks for the next; with none left it is not offered", async () => {
  const { find, emitted, set } = await mount(DecidePanel, { ...base, left: 2 });
  assert.equal(text(find("[data-test=card-decide-next]")), "Carte suivante (2 autres à trancher)");
  assert.equal(find("[data-test=card-decide-next]")!.getAttribute("variant"), "outline");   // the verdict is the main act while it waits
  (find("[data-test=card-decide-next]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.skip, [[]]);
  await set({ left: 0 });
  assert.equal(find("[data-test=card-decide-next]"), null);
});

test("the card is read before it is drawn", async () => {
  const { find } = await mount(DecidePanel, { ...base, detail: null });
  assert.match(text(find("[data-test=card-decide-reading]"))!, /se lit/);
});

const other = (n: number) => detail({ card: { ...awaiting.card, id: n, title: `Carte ${n}` }, awaited: awaiting.awaited });
const later = (ms = 40) => new Promise((r) => setTimeout(r, ms));
const foot = (find: (s: string) => Element | null) => [find("[data-test=card-option-framing-ok]"), find("[data-test=card-decide-next]")] as (HTMLButtonElement | null)[];

test("the first opening is not an arrival: nothing moves, the foot is active, no focus move, no announcement, no mark", async () => {
  const { find, findAll } = await mount(DecidePanel, { ...base, left: 1 });
  await later();
  assert.equal(findAll("[data-move]").length, 0);
  assert.equal(find("[data-test=card-decide-foot]")!.hasAttribute("inert"), false);
  assert.equal(text(find("[data-test=card-decide-live]")), "");
  assert.equal(find("[data-arrived]"), null);
  assert.notEqual(document.activeElement, find("[data-test=card-decide-title]"));
  assert.deepEqual(foot(find).map((b) => b?.disabled), [false, false]);
});

test("another card slides in: the title, the description and the body move and the foot is inert, its buttons not greyed; then the focus is on the title, the card is announced and its number marked", async () => {
  const { find, findAll, set } = await mount(DecidePanel, { ...base, left: 1 });
  await set({ detail: other(2) });
  assert.equal(findAll("[data-move=forward]").length >= 3, true);
  assert.equal(find("[data-test=card-decide-title]")!.getAttribute("data-move"), "forward");
  assert.equal(find("[data-test=card-decide-read]")!.closest("[data-move]")!.getAttribute("data-move"), "forward");
  assert.equal(find("[data-test=card-decide-foot]")!.hasAttribute("inert"), true);
  assert.deepEqual(foot(find).map((b) => b?.disabled), [false, false]);
  await later();
  assert.equal(findAll("[data-move]").length, 0);
  assert.equal(find("[data-test=card-decide-foot]")!.hasAttribute("inert"), false);
  assert.equal(document.activeElement, find("[data-test=card-decide-title]"));
  assert.equal(text(find("[data-test=card-decide-live]")), "Carte #2 : Carte 2");
  assert.equal(find("[data-description] [data-arrived]") !== null, true);
});

test("a verdict on the framing of a card with a plan and an architecture: three tabs, the framing first and open, the only one marked as the verdict's subject", async () => {
  const plan = { ...framing, id: 6, type: "plan", name: "plan.md" }, archi = { ...framing, id: 7, type: "archi", name: "archi.md" };
  const { find, findAll } = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(framing, true), piece(plan), piece(archi)], texts: { 5: "# Le cadrage", 6: "# Le plan", 7: "# L'archi" } });
  const tabs = findAll("[data-test=card-decide-tabs] button");
  assert.equal(tabs.length, 3);
  assert.equal(tabs[0]!.getAttribute("aria-pressed"), "true");
  assert.deepEqual(tabs.map((t) => t.querySelector("[data-icon]")?.getAttribute("data-icon") ?? null), ["i-lucide-gavel", null, null]);
  assert.equal(text(tabs[0]!.querySelector(".sr-only")), "Objet du verdict");
  const name = find("[data-test=card-decide-piece-name]")!;
  assert.equal(text(name), "cadrage.md");
  assert.equal(text(find("[data-test=card-decide-piece] [data-test=card-decide-aimed]")), "Objet du verdict");
  (tabs[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(text(find("[data-test=card-decide-piece-name]")), "plan.md");
  assert.equal(find("[data-test=card-decide-aimed]"), null);
});

test("a piece drawn as text is a <pre>, and while it is being read says so", async () => {
  const notes = { ...framing, id: 8, type: "notes", name: "notes.txt" };
  const { find, set } = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(notes, false, 1, "text")], texts: { 8: "Une note" } });
  assert.equal(text(find("[data-test=card-decide-piece] pre")), "Une note");
  await set({ texts: {} });
  assert.equal(find("[data-test=card-decide-piece] pre"), null);
  assert.equal(find("[data-test=card-decide-piece] .card-decide__quiet") !== null, true);
});

test("a demo shows its images, a click opens the viewer in their place, → steps and « Fermer » brings the grid back", async () => {
  const shots = [{ ...framing, id: 9, type: "demo", name: "avant.png" }, { ...framing, id: 10, type: "demo", name: "apres.png" }];
  const { find, findAll } = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(shots[0]!, false, 3, "image", shots)], texts: {} });
  assert.deepEqual(findAll("[data-test=card-decide-images] img").map((i) => i.getAttribute("src")), ["/api/cards/1/artifacts/9", "/api/cards/1/artifacts/10"]);
  assert.equal(find("[data-test=card-decide-piece] pre"), null);
  assert.equal(find("[data-test=card-decide-piece] a"), null);
  (findAll("[data-test=card-decide-image-open]")[0] as HTMLButtonElement).click();
  await later(2);
  assert.equal(find("[data-test=card-decide-images]"), null);
  assert.equal(find("[data-test=card-decide-viewer] img")!.getAttribute("src"), "/api/cards/1/artifacts/9");
  (find("[data-test=viewer-next]") as HTMLButtonElement).click();
  await later(2);
  assert.equal(find("[data-test=card-decide-viewer] img")!.getAttribute("src"), "/api/cards/1/artifacts/10");
  (find("[data-test=card-decide-viewer-close]") as HTMLButtonElement).click();
  await later(2);
  assert.equal(find("[data-test=card-decide-viewer]"), null);
  assert.equal(findAll("[data-test=card-decide-image-open]").length, 2);
});

test("Escape closes the viewer first and leaves the panel open, then closes the panel", async () => {
  const shot = { ...framing, id: 9, type: "demo", name: "avant.png" };
  const { find, findAll, emitted } = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(shot, false, 1, "image", [shot])], texts: {} });
  (findAll("[data-test=card-decide-image-open]")[0] as HTMLButtonElement).click();
  await later(2);
  escape(find);
  await later(2);
  assert.equal(find("[data-test=card-decide-viewer]"), null);
  assert.equal(emitted["update:open"], undefined);
  escape(find);
  await later(2);
  assert.deepEqual(emitted["update:open"], [[false]]);
});

test("changing tab or card closes the viewer", async () => {
  const shot = { ...framing, id: 9, type: "demo", name: "avant.png" };
  const props = { ...base, answers, pieces: [piece(shot, false, 1, "image", [shot])], texts: {} };
  const { find, findAll, set } = await mount(DecidePanel, props);
  const open = async () => { (findAll("[data-test=card-decide-image-open]")[0] as HTMLButtonElement).click(); await later(2); };
  await open();
  (findAll("[data-test=card-decide-tabs] button")[1] as HTMLButtonElement).click();
  await later(2);
  (findAll("[data-test=card-decide-tabs] button")[0] as HTMLButtonElement).click();
  await later(2);
  assert.equal(find("[data-test=card-decide-viewer]"), null);
  await open();
  await set({ detail: other(2) });
  await later();
  assert.equal(find("[data-test=card-decide-viewer]"), null);
});

test("a piece drawn as a link (pruned or of an unknown kind) keeps its way to the card's page, and nothing of it is read as text", async () => {
  const demo = { ...framing, id: 9, type: "demo", name: "avant.png" };
  const { find } = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(demo, false, 3, "link")], texts: {} });
  const link = find("[data-test=card-decide-piece] a")!;
  assert.equal(text(link), "Voir ce dépôt sur la page de la carte");
  assert.equal(link.getAttribute("href"), "/cards/1/artifacts/demo/3");
  assert.equal(find("[data-test=card-decide-piece] pre"), null);
  assert.equal(find("[data-test=card-decide-piece] .md"), null);
});

test("a video is a player with controls on the artifact's address, a prototype a frame sandboxed to scripts alone; neither waits for a text", async () => {
  const clip = { ...framing, id: 10, type: "clip", name: "demo.mp4" };
  const proto = { ...framing, id: 11, type: "proto", name: "proto.html" };
  const { find } = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(clip, false, 1, "video")], texts: {} });
  const video = find("[data-test=card-decide-piece] video") as HTMLVideoElement;
  assert.equal(video.hasAttribute("controls"), true);
  assert.equal(video.getAttribute("src"), "/api/cards/1/artifacts/10");
  const p = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(proto, false, 1, "prototype")], texts: {} });
  const frame = p.find("[data-test=card-decide-piece] iframe")!;
  assert.equal(frame.getAttribute("sandbox"), "allow-scripts");
  assert.equal(frame.getAttribute("src"), "/api/cards/1/artifacts/11");
  assert.equal(p.find("[data-test=card-decide-piece] .card-decide__quiet"), null);
});

const widen = (find: (s: string) => Element | null) => find("[data-test=card-decide-widen]") as HTMLButtonElement;
const escape = (find: (s: string) => Element | null) => find("[data-slideover]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));

test("« Agrandir » widens the panel and says « Réduire »; a second click brings it back; it stands before « Sa page »", async () => {
  const { find, findAll } = await mount(DecidePanel, base);
  const content = () => find("[data-slideover]")!.getAttribute("data-ui-content");
  assert.equal(content(), "card-decide");
  assert.equal(widen(find).getAttribute("aria-pressed"), "false");
  assert.equal(widen(find).getAttribute("aria-label"), "Agrandir");
  assert.equal(widen(find).parentElement!.getAttribute("data-tip"), "Agrandir");
  widen(find).click();
  await later(2);
  assert.equal(widen(find).getAttribute("aria-pressed"), "true");
  assert.match(content()!, /card-decide--wide/);
  assert.equal(widen(find).parentElement!.getAttribute("data-tip"), "Réduire");
  widen(find).click();
  await later(2);
  assert.equal(widen(find).getAttribute("aria-pressed"), "false");
  assert.equal(content(), "card-decide");
  const order = findAll("[data-test=card-decide-widen], [data-test=card-decide-page]").map((e) => e.getAttribute("data-test"));
  assert.deepEqual(order, ["card-decide-widen", "card-decide-page"]);
});

test("a wide panel stays wide on another card, and goes back to normal when it is closed and opened again", async () => {
  const { find, set } = await mount(DecidePanel, { ...base, left: 1 });
  widen(find).click();
  await later(2);
  await set({ detail: other(2) });
  await later();
  assert.match(find("[data-slideover]")!.getAttribute("data-ui-content")!, /card-decide--wide/);
  assert.equal(find("[data-test=card-decide-foot] [data-test=card-decisions]") !== null, true);
  assert.equal(find("[data-test=card-decide-foot] [data-test=card-decide-next]") !== null, true);
  await set({ open: false });
  await set({ open: true });
  assert.equal(find("[data-slideover]")!.getAttribute("data-ui-content"), "card-decide");
});

test("wide, Escape narrows the panel and does not close it; narrow, Escape closes it", async () => {
  const { find, emitted } = await mount(DecidePanel, base);
  widen(find).click();
  await later(2);
  escape(find);
  await later(2);
  assert.equal(emitted["update:open"], undefined);
  assert.equal(find("[data-slideover]")!.getAttribute("data-ui-content"), "card-decide");
  escape(find);
  await later(2);
  assert.deepEqual(emitted["update:open"], [[false]]);
});

test("once the verdict is taken, the pieces stay and « Carte suivante » becomes the main button", async () => {
  const done = detail({ awaited: [], decisions: [{ id: 6, decision: "framing", option: "go", text: "Verdict de cadrage : Go", green: true, note: "", at: "2026-11-19T12:50:31Z", actor: "director", actor_name: "director" }] });
  const { find } = await mount(DecidePanel, { ...base, detail: done, left: 1 });
  assert.equal(text(find("[data-test=card-decide-piece-name]")), "cadrage.md");
  assert.equal(find("[data-test=card-decide-next]")!.getAttribute("variant"), "solid");
});

test("a link the verdict is taken on is drawn in the panel, with a way to open it, not sent to the card's page", async () => {
  const pr = { ...framing, id: 9, type: "pr", name: "Corriger le crash", url: "https://github.com/acme/app/pull/12" };
  const { find } = await mount(DecidePanel, { ...base, answers: [], pieces: [piece(pr, true, 1, "link")], texts: {} });
  assert.equal(find("[data-test=card-link-open]")!.getAttribute("href"), "https://github.com/acme/app/pull/12");
  assert.match(text(find("[data-test=card-link-9]"))!, /Corriger le crash/);
});

test("« Geler » stands in the foot beside « Carte suivante », and asks to freeze the card; a frozen card does not offer it", async () => {
  const { find, emitted, set } = await mount(DecidePanel, { ...base, left: 1 });
  const freeze = find("[data-test=card-decide-freeze]") as HTMLButtonElement;
  assert.equal(text(freeze), "Geler");
  assert.equal(freeze.getAttribute("title") ?? freeze.getAttribute("aria-label"), "Geler la carte et passer à la suivante");
  freeze.click();
  assert.deepEqual(emitted.freeze, [[]]);
  await set({ detail: { ...awaiting, activity: { ...awaiting.activity, word: "paused" } } });
  assert.equal(find("[data-test=card-decide-freeze]"), null);
});
