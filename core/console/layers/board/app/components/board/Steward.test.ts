import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import type { BoardConversation, BoardSteward } from "../../utils/boardTeam.ts";
import type { BoardView } from "../../utils/boards.ts";
import Steward from "./Steward.vue";

startEach(import.meta.url);

const board = { id: "flux", name: "Le flux", problem: "" } as BoardView;
const steward = { id: "s1", name: "steward-flux", label: "Ravel · steward · Le flux", status: "done", pending: 0 } as BoardSteward;
const talk = (name: string, archived = false) => ({ name, key: `assignment:${name.length}`, working: false, archived, title: "Steward du board Le flux", cost_usd: 0, due: false, current: null }) as unknown as BoardConversation;
const persona = { id: "r1", name: "Ravel", has_face: false };
const told: [string, File[]][] = [];
const send = async (text: string, files: File[]) => { told.push([text, files]); };
const base = { persona, board, shown: "", send, busy: false, failure: "", open: true, message: "", files: [] as File[], conversations: [] as BoardConversation[], selected: "", fresh: false, archived: false, tally: { open: 0, yours: 0 }, narrow: false };

const say = async (find: (s: string) => Element | null, field: string, text: string) => {
  const f = find(`textarea[data-test=${field}]`) as HTMLTextAreaElement;
  f.value = text;
  f.dispatchEvent(new Event("input"));
  await nextTick();
  find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
};

test("without a steward, the panel says the first message makes it born, and sends it", async () => {
  told.length = 0;
  const { find } = await mount(Steward, { ...base, steward: null });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Conversation avec le Steward de Le flux");
  assert.equal(find("[data-description]"), null);
  assert.equal(find("[data-test=talk-head-fresh]")!.textContent, "Nouvelle conversation");
  assert.equal(find("[data-test=board-steward-page]"), null);
  assert.match(find("[data-test=board-talk-start]")!.textContent!, /le premier message le fait naître/);
  await say(find, "board-talk", "Où en est le board ?");
  assert.deepEqual(told, [["Où en est le board ?", []]]);
});

test("a steward leads to its session page by its id, while its conversation is read", async () => {
  const { find } = await mount(Steward, { ...base, steward, shown: "s1" });
  assert.equal(find("[data-test=board-steward-page]")!.getAttribute("href"), "/observability/sessions/s1");
  assert.equal(find("[data-test=board-steward-page]")!.textContent, "Session");
  assert.equal(find("[data-test=talk-head-agent]")!.getAttribute("href"), "/agents/r1");
  assert.match(find("[data-test=board-talk-start]")!.textContent!, /La conversation se lit/);
});

test("a board whose definition no longer reads asks its steward to help repair it", async () => {
  const { find } = await mount(Steward, { ...base, steward: null, board: { ...board, problem: "illisible" } });
  assert.equal(find("[data-test=board-talk]")!.getAttribute("placeholder"), "Aide-moi à réparer sa définition.");
  const plain = await mount(Steward, { ...base, steward: null });
  assert.equal(plain.find("[data-test=board-talk]")!.getAttribute("placeholder"), "Où en est le board ?");
});

test("the conversations are a column beside the chat: a row each, one chosen, a new one begun, the archived drawn when asked", async () => {
  const conversations = [talk("steward-flux.2"), talk("steward-flux.3"), talk("steward-flux", true)];
  const { find, findAll, emitted } = await mount(Steward, { ...base, steward, conversations, selected: "steward-flux.2" });
  assert.equal(findAll("[data-test=board-talk-row]").length, 2);
  (find("[data-test=board-talk-new]") as HTMLElement).click();
  assert.deepEqual(emitted.begin, [[]]);
  const shown = await mount(Steward, { ...base, steward, conversations, selected: "steward-flux.2", archived: true });
  const rows = shown.findAll("[data-test=board-talk-row]");
  assert.equal(rows.length, 3);
  (rows[2]!.querySelector("[data-test=board-talk-pick]") as HTMLElement).click();
  assert.deepEqual(shown.emitted.pick, [["steward-flux"]]);
  assert.ok(find("[data-test=board-talk-archived]"));
});

test("a live conversation is closed from its row, an archived one is not offered it", async () => {
  const conversations = [talk("steward-flux.2"), talk("steward-flux.3"), talk("steward-flux", true)];
  const live = await mount(Steward, { ...base, steward, conversations, selected: "steward-flux.2", archived: true });
  const dones = live.findAll("[data-test=board-talk-done]");
  assert.equal(dones.length, 2);
  (dones[0] as HTMLElement).click();
  assert.deepEqual(live.emitted.close, [["assignment:14", "done"]]);
  const begun = await mount(Steward, { ...base, steward: null, conversations, selected: "", fresh: true });
  assert.match(begun.find("[data-test=board-talk-start]")!.textContent!, /Nouvelle conversation/);
  assert.equal(begun.find("[data-test=board-talk-new]")!.getAttribute("aria-current"), "true");
});

test("the panel is about 80 rem in two columns on a wide screen, a drawer over the page that leaves its edge in sight on a narrow one, the list folding above the chat", () => {
  const css = readFileSync(new URL("../../../../../app/assets/css/components/board.css", import.meta.url), "utf8");
  const rem = (name: string) => Number(new RegExp(`${name}: *([0-9.]+)rem`).exec(css)![1]) * 16;
  const width = rem("--sk-talk-width");
  assert.match(css, /\.board-talk \{[^}]*max-width: min\(var\(--sk-talk-width\), 100vw\); \}/);   // a token, not a literal
  assert.ok(Math.min(width, 1440) >= 0.7 * 1440);   // at 1440 px: at least 70 % of the window
  assert.match(css, /@media \(max-width: 700px\) \{\s*\.board-talk:not\(\.board-talk--docked\) \{ max-width: calc\(100vw - 3rem\); \}/);   // under 700 px: a drawer, not the whole window
  assert.match(css, /\.board-talk--docked \{[^}]*top: var\(--sk-head-bottom, var\(--sk-bar-h\)\)/);   // docked, under the page's header, which sticks over the column
  assert.match(css, /\.board-talk__layout \{[^}]*grid-template-columns: var\(--sk-talk-list\) minmax\(0, 1fr\)/);
  assert.match(css, /@media \(max-width: 1100px\) \{\s*\.board-talk__layout \{ grid-template-columns: minmax\(0, 1fr\)/);   // folded above the chat
  assert.match(css, /\.board-talk__layout\[data-folded\] \{ grid-template-columns: minmax\(0, 1fr\)/);   // a folded list leaves the chat the whole width
});

test("the runs' bar is a light line: no box, no shadow", () => {
  const css = readFileSync(new URL("../../../../../app/assets/css/components/board.css", import.meta.url), "utf8");
  assert.match(css, /\.board-talk \.runnav__bar \{ border: 0; background: none; box-shadow: none; \}/);
});

test("a conversation shown has a pencil in the panel's head that retitles it through the session's route and tells the page; a new one has none", async () => {
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "steward-flux", status: "done", owner: "" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("POST /api/sessions/s1/annotate", { id: "s1" });
  const shown = await mount(Steward, { ...base, steward: { ...steward, title: "Les cartes bloquées" }, shown: "s1", selected: "steward-flux" });
  await settle();
  assert.equal(shown.find("[data-test=title-text]")!.textContent, "Les cartes bloquées");
  (shown.find("[data-test=title-edit]") as HTMLElement).click();
  await nextTick();
  const input = shown.find("[data-test=title-input]") as HTMLInputElement;
  input.value = "Mon titre";
  input.dispatchEvent(new Event("input"));
  shown.find(".sess-title__form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.deepEqual(gateway.to("POST /api/sessions/s1/annotate")[0]!.body, { title: "Mon titre" });
  assert.deepEqual(shown.emitted.retitled, [[]]);
  const begun = await mount(Steward, { ...base, steward: null, fresh: true });
  assert.equal(begun.find("[data-test=title]"), null);
  assert.equal(begun.find("[data-test=board-steward-page]"), null);
});

const layout = (r: { find: (s: string) => Element | null }) => r.find(".board-talk__layout")!;
const rowsOf = (r: { findAll: (s: string) => Element[] }) => r.findAll("[data-test=board-talk-row]").length;
const pair = [talk("steward-flux.2"), talk("steward-flux")];

test("one conversation: the list is folded at the opening, its rows hidden, « Nouvelle » still there", async () => {
  const r = await mount(Steward, { ...base, steward, conversations: [talk("steward-flux")], selected: "steward-flux" });
  assert.equal(rowsOf(r), 0);
  assert.equal(layout(r).getAttribute("data-folded"), "");
  assert.equal(r.find("[data-test=board-talks-toggle]")!.getAttribute("aria-expanded"), "false");
  assert.ok(r.find("[data-test=board-talk-new]"));
});

test("two conversations: the list is unfolded on a wide screen, folded on a narrow one", async () => {
  const wide = await mount(Steward, { ...base, steward, conversations: pair, selected: "steward-flux" });
  assert.equal(rowsOf(wide), 2);
  assert.equal(layout(wide).getAttribute("data-folded"), null);
  const narrow = await mount(Steward, { ...base, steward, conversations: pair, selected: "steward-flux", narrow: true });
  assert.equal(rowsOf(narrow), 0);
  assert.equal(layout(narrow).getAttribute("data-folded"), "");
});

test("a second conversation unfolds the list while the Director has chosen nothing, and a choice holds", async () => {
  const r = await mount(Steward, { ...base, steward, conversations: [talk("steward-flux")], selected: "steward-flux" });
  assert.equal(rowsOf(r), 0);
  await r.set({ conversations: pair });
  assert.equal(rowsOf(r), 2);
  (r.find("[data-test=board-talks-toggle]") as HTMLElement).click();   // the Director folds it
  await nextTick();
  assert.equal(rowsOf(r), 0);
  await r.set({ conversations: [talk("c"), ...pair] });
  assert.equal(rowsOf(r), 0);
});

test("closing and opening the panel again brings back the default", async () => {
  const r = await mount(Steward, { ...base, steward, conversations: pair, selected: "steward-flux" });
  (r.find("[data-test=board-talks-toggle]") as HTMLElement).click();
  await nextTick();
  assert.equal(rowsOf(r), 0);
  await r.set({ open: false });
  await r.set({ open: true });
  assert.equal(rowsOf(r), 2);
});

const request = (id: number, title: string) => ({ id, title, state: "cadrage" });
const evolution = (more: Record<string, unknown> = {}) => ({
  available: true, mode: "talk", requests: [request(212, "Limite de la colonne Revue")], activity: { 212: { handler_name: "Boulanger" } }, shown: null, waiting: false,
  target: "Medicis", ...more,
});

test("without a board of its own the panel has no evolution: no section, no request", async () => {
  const { find } = await mount(Steward, { ...base, steward, evolution: evolution({ available: false }) });
  assert.equal(find("[data-test=evolutions]"), null);
  assert.equal(find("[data-test=ask-evolution]"), null);
});

test("with one, the open requests of the board are listed under its conversations, and a pick or an ask is told to the page", async () => {
  const { find, emitted } = await mount(Steward, { ...base, steward, evolution: evolution() });
  assert.match(find("[data-test=evolutions]")!.textContent!, /Limite de la colonne Revue/);
  (find("[data-test=evolution-pick]") as HTMLElement).click();
  assert.equal((emitted.pickEvolution![0]![0] as { id: number }).id, 212);
  (find("[data-test=evolution-ask]") as HTMLElement).click();
  assert.equal(emitted.askEvolution?.length, 1);
});

test("a request being written shows its composer, whose provenance is the board; sending asks", async () => {
  const { find, emitted } = await mount(Steward, { ...base, steward, message: "Une limite à 3", evolution: evolution({ mode: "request" }) });
  assert.equal(find("[data-test=ask-evolution]")!.getAttribute("data-from"), "board:flux");
  assert.match(find("[data-test=ask-evolution-to]")!.textContent!, /Medicis/);
  assert.equal(find("[data-test=board-talk]"), null);
  (find("[data-test=ask-evolution-composer]") as HTMLElement).dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true }));
  assert.equal(emitted.asked?.length, 1);
});

test("a request asked shows its card's link and its handler's conversation, where the Director goes on talking", async () => {
  told.length = 0;
  const { find, emitted } = await mount(Steward, { ...base, steward, shown: "s-214", evolution: evolution({ mode: "card", shown: { card: 214, session: "s-214" } }) });
  assert.equal(find("[data-test=evolution-card-link]")!.getAttribute("href"), "/cards/214");
  assert.equal(find("[data-test=evolution-waiting]"), null);
  assert.equal(find("[data-test=ask-evolution]"), null);
  assert.ok(find("[data-test=evolution-bar]"), "the bar leads back, under the head");
  await say(find, "evolution-talk", "Et pour la colonne Test ?");
  assert.deepEqual(told, [["Et pour la colonne Test ?", []]]);
  (find("[data-test=evolution-back]") as HTMLElement).click();
  assert.equal(emitted.leave?.length, 1);
});

test("a handler that waits for its place is said waiting, with the card's link kept", async () => {
  const { find } = await mount(Steward, { ...base, steward, evolution: evolution({ mode: "card", shown: { card: 214, session: "" }, waiting: true }) });
  assert.match(find("[data-test=evolution-waiting]")!.textContent!, /en attente de place/);
  assert.equal(find("[data-test=evolution-card-link]")!.getAttribute("href"), "/cards/214");
  assert.equal(find("[data-test=board-talk]"), null);
});

test("docked, the conversation is a column of the page: no panel over it, the same head and chat, closed by its cross", async () => {
  const { find, emitted } = await mount(Steward, { ...base, steward, docked: true });
  assert.equal(find("[data-slideover]"), null);
  assert.ok(find("aside.board-talk--docked [data-test=board-talk-start]"));
  assert.equal(find("aside.board-talk--docked [data-test=board-steward-page]")!.getAttribute("href"), "/observability/sessions/s1");
  find("aside.board-talk--docked [data-test=talk-head-close]")?.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted["update:open"], [[false]]);
});

test("docked and closed, nothing is drawn; not docked, it is the panel as before", async () => {
  assert.equal((await mount(Steward, { ...base, steward, docked: true, open: false })).find("aside.board-talk--docked"), null);
  assert.ok((await mount(Steward, { ...base, steward, docked: false })).find("[data-slideover]"));
});

test("about a state of the drawing: a chip says which one goes with the message, a cross lets it go, and none says to choose one; a board's own page, with no drawing, says nothing", async () => {
  const about = await mount(Steward, { ...base, steward: null, about: { id: "review", label: "Revue" }, states: ["review"] });
  assert.match(about.find("[data-test=board-talk-about]")!.textContent!, /à propos de Revue/);
  assert.match(about.find("[data-test=board-talk-about]")!.textContent!, /part avec votre message/);
  about.find("[data-test=board-talk-about-drop]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(about.emitted.unabout, [[]]);
  const none = await mount(Steward, { ...base, steward: null, about: null, states: ["review"] });
  assert.equal(none.find("[data-test=board-talk-about-drop]"), null);
  assert.match(none.find("[data-test=board-talk-about]")!.textContent!, /Choisissez un état dans le dessin/);
  assert.equal((await mount(Steward, { ...base, steward: null })).find("[data-test=board-talk-about]"), null);
});

test("a state the steward names is a chip: pressing it chooses that state in the drawing", async () => {
  const { find, emitted } = await mount(Steward, { ...base, steward, shown: "s1", states: ["review"] });
  const chat = find(".board-talk__layout")!;
  chat.insertAdjacentHTML("beforeend", "<p><code data-state-chip role=button>review</code><code>other</code></p>");
  (chat.querySelector("[data-state-chip]") as HTMLElement).click();
  (chat.querySelectorAll("code")[1] as HTMLElement).click();
  assert.deepEqual(emitted.pickState, [["review"]]);
});
