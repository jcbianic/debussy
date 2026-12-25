import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick, ref } from "vue";
import { mount } from "../../../test/mount.ts";
import { homeGroups } from "../../utils/home.ts";
import Awaiting from "./Awaiting.vue";

const NOW = Date.parse("2026-11-17T12:00:00Z");
const wait = (id: number, board: string, since: string, o: { word?: string; late?: boolean } = {}) =>
  ({ card: { id, board, title: `Carte ${id}` }, word: o.word ?? "awaits", since, late: o.late ?? false, waiting: [] }) as never;
const boards = [{ id: "debussy", name: "Debussy", color: "violet", icon: "rocket" }, { id: "site", name: "Site", color: "blue", icon: "globe" }];
const groups = homeGroups([wait(1, "site", "2026-11-17T10:00:00Z", { word: "asks" }), wait(2, "debussy", "2026-11-16T12:00:00Z", { late: true }), wait(3, "debussy", "2026-11-17T09:00:00Z")], boards);
const facts = { act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], window: "", until: "", ledger: 0, reads: 0 };
const behind = { ...facts, kind: "behind", tone: "warn", by: "tag", count: 1, latest: "0.2.0", running: "0.1.0", updatable: true, act: "update" };
const open = { ...facts, kind: "session_failed", tone: "bad", status: "failed", act: "open", session: "0b6a", session_name: "demo" };
const props = (o: Record<string, unknown> = {}) => ({ groups, items: [], cards: "ok", attention: "ok", clock: () => NOW, ...o });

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
  assert.equal(find("[data-test=home-attention-behind] [data-test=home-attention-go]")!.getAttribute("href"), "/instance");
  assert.match(find("[data-test=home-attention-behind]")!.textContent!, /Debussy 0.2.0 est publié/);
  assert.equal(find("[data-test=home-attention-session_failed] [data-test=home-attention-go]")!.getAttribute("href"), "/observability/sessions/0b6a");
  assert.equal(find("[data-test=home-instance] button:not(.disclosure__head)"), null, "no act with a stake is done from the Home");
});

test("UX 5: a notice of the instance opens on a plain sentence, its technical detail in a closed fold « Détails »", async () => {
  const open11 = { ...facts, kind: "mcp_unrestricted", tone: "info", act: "agents", count: 11, agents: [{ id: "a", name: "A" }, { id: "b", name: "B" }], connectors: [] };
  const unreadable = { ...facts, kind: "unreadable", tone: "bad", why: "ligne 3" };
  const { find, set } = await mount(Awaiting, props({ groups: [], items: [open11, unreadable] }));
  const [rights, file] = ["mcp_unrestricted", "unreadable"].map((k) => find(`[data-test=home-attention-${k}]`)!);
  assert.equal(rights!.querySelector("b")!.textContent, "11 agents ont accès à tous les connecteurs du compte");
  for (const row of [rights!, file!]) {
    assert.doesNotMatch(row.textContent!, /\.toml|\bmcp\b/);
    assert.equal(row.querySelector(".disclosure__head")!.getAttribute("aria-expanded"), "false");
    assert.equal(row.querySelector(".disclosure__head")!.textContent!.trim(), "Détails");
  }
  (file!.querySelector(".disclosure__head") as HTMLElement).click();
  await set({});
  assert.match(file!.textContent!, /debussy\.toml : ligne 3/);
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

const quota = { ...facts, kind: "quota", tone: "bad", window: "seven_day", until: new Date(Date.now() + (95 * 60 + 30) * 1000).toISOString(), count: 3 };

test("the closed quota's line counts the cards in line, says when they resume and carries the one click to relaunch and the way to the quota", async () => {
  const { find, emitted } = await mount(Awaiting, props({ items: [quota], clock: () => Date.now() }));
  const line = find("[data-test=home-attention-quota]")!;
  assert.equal(line.tagName, "DIV", "a button cannot live inside a link");
  assert.match(line.textContent!, /Quota atteint \(7 jours\) : 3 cartes en file/);
  assert.match(line.textContent!, /Rien ne démarre ; tout repart seul à \d{2}:\d{2} \(dans 1 h 3\d min\)\./);
  assert.equal(find("[data-test=home-quota-see]")!.getAttribute("href"), "/observability/quota");
  (find("[data-test=home-quota-relaunch]") as HTMLButtonElement).click();
  assert.equal(emitted.relaunch?.length, 1);
  assert.equal(find("[data-test=home-quota-refused]"), null);
});

test("a relaunch under way disables the button; one that found the quota still closed says so, and the line is gone once the quota reopens", async () => {
  const { find, set } = await mount(Awaiting, props({ items: [quota], clock: () => Date.now(), relaunching: true }));
  const button = find("[data-test=home-quota-relaunch]") as HTMLButtonElement;
  assert.deepEqual([button.disabled, button.textContent!.trim()], [true, "Lecture du quota…"]);
  await set({ relaunching: false, refusedAt: "2026-11-09T14:26:00Z" });
  assert.match(find("[data-test=home-quota-refused]")!.textContent!, /Relancé à \d{2}:\d{2} : le quota est toujours fermé, rien n'est reparti\./);
  await set({ items: [], refusedAt: "" });
  assert.equal(find("[data-test=home-attention-quota]"), null);
});

const line = (o = {}) => ({ id: 4, actor: "s1", actor_name: "Schubert", at: "2026-11-17T09:00:00Z", by: "", kind: "question", label: "Question au Directeur", text: "Je fusionne la PR 980 en squash ?", answerable: [{ id: "answer", label: "Réponse", answers: "question", by: "director" }], ...o });
const asking = (id: number, waiting: unknown[]) => ({ ...(wait(id, "debussy", "2026-11-17T09:00:00Z", { word: "asks" }) as object), waiting }) as never;
const given = (id: number, o = {}) => ({
  card: { id, board: "debussy", title: `Carte ${id}` },
  receipt: { at: "2026-11-17T11:55:00Z", line: 7, to: 4, recipient: "s1", recipient_name: "Schubert", step: "sent", read_at: "", resumed_at: "", said: "", lost_at: "2026-11-17T12:00:00Z", until: "", ...o },
}) as never;

test("a card that asks draws each question with its author and text, and keeps « voir #N »", async () => {
  const { find, findAll } = await mount(Awaiting, props({ groups: homeGroups([asking(1, [line(), line({ id: 6, text: "Et la 981 ?" })])], boards) }));
  assert.equal(findAll("[data-test=home-card-1] [data-test=question]").length, 2);
  assert.match(find("[data-test=home-card-1] [data-test=question-who]")!.textContent!, /Schubert/);
  assert.equal(find("[data-test=home-card-1] [data-test=question-text]")!.textContent, "Je fusionne la PR 980 en squash ?");
  assert.equal(find("[data-test=home-card-see]")!.getAttribute("href"), "/cards/1");
  assert.match(find("[data-test=home-card-see]")!.textContent!, /#1/);
});

test("a reply typed in a question is relayed with its card", async () => {
  const { find, emitted } = await mount(Awaiting, props({ groups: homeGroups([asking(1, [line()])], boards) }));
  (find("[data-test=question-reply]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const area = find("textarea") as HTMLTextAreaElement;
  area.value = "Oui.";
  area.dispatchEvent(new Event("input", { bubbles: true }));
  await new Promise((r) => setTimeout(r, 0));
  area.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));
  assert.deepEqual(emitted.reply, [[1, { kind: "answer", to: 4, text: "Oui." }]]);
});

test("« Vos réponses » lists each answer given with its receipt; « Non reçue » appears with the clock, and « Lui redire » emits", async () => {
  const answered = [given(9), given(10, { step: "resumed", lost_at: "", until: "2026-11-17T12:05:00Z", said: "Je relance." })];
  const { find, findAll, emitted, set } = await mount(Awaiting, props({ groups: [], answered, clock: () => NOW - 60_000 }));
  assert.equal(findAll("[data-test=home-answers] [data-test=receipt]").length, 2);
  assert.equal(find("[data-test=receipt-retell]"), null, "five minutes have not passed");
  await set({ clock: () => NOW + 60_000 });
  assert.match(find("[data-test=home-answer-9]")!.textContent!, /Non reçue/);
  (find("[data-test=receipt-retell]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.retell, [[9, 7]]);
});

test("an answer resumed past its `until` leaves « Vos réponses »", async () => {
  const { find } = await mount(Awaiting, props({ groups: [], answered: [given(10, { step: "resumed", lost_at: "", until: "2026-11-17T11:59:00Z" })] }));
  assert.equal(find("[data-test=home-answers]"), null);
});

test("what awaits rests: a tick that changes no word draws nothing again, one that moves a card's wait does", async () => {
  const at = ref(NOW);
  const { updates, find } = await mount(Awaiting, props({ items: [behind], answered: [given(9)], clock: () => at.value }));
  updates();
  at.value += 30_000;
  await nextTick();
  assert.deepEqual(updates(), {});
  at.value += 30_000;
  await nextTick();
  assert.notDeepEqual(updates(), {});
  assert.match(find("[data-test=home-card-1]")!.textContent!, /2 h 01/);
});
