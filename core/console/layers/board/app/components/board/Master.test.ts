import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardConversation, BoardMaster, BoardView } from "../../utils/boards.ts";
import Master from "./Master.vue";

const board = { id: "flux", name: "Le flux", problem: "" } as BoardView;
const master = { id: "s1", name: "master-flux", status: "done", pending: 0 } as BoardMaster;
const talk = (name: string, archived = false) => ({ name, archived }) as BoardConversation;
const base = { board, chat: null, now: 0, busy: false, failure: "", open: true, message: "", conversations: [] as BoardConversation[], selected: "", fresh: false, archived: false };

test("without a master, the panel says the first message makes it born, and sends it", async () => {
  const { find, emitted } = await mount(Master, { ...base, master: null, message: "Où en est le board ?" });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Master · Le flux");
  assert.equal(find("[data-description]")!.textContent, "pas encore démarré");
  assert.equal(find("[data-test=board-master-page]"), null);
  assert.match(find("[data-test=board-talk-start]")!.textContent!, /le premier message le fait naître/);
  find("[data-test=board-talk-start] form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
});

test("a master leads to its session page by its id, while its conversation is read", async () => {
  const { find } = await mount(Master, { ...base, master });
  assert.equal(find("[data-description]")!.textContent, "master-flux");
  assert.equal(find("[data-test=board-master-page]")!.getAttribute("href"), "/sessions/s1");
  assert.match(find("[data-test=board-talk-start]")!.textContent!, /La conversation se lit/);
});

test("a board whose definition no longer reads asks its master to help repair it", async () => {
  const { find } = await mount(Master, { ...base, master: null, board: { ...board, problem: "illisible" } });
  assert.equal(find("[data-test=board-talk]")!.getAttribute("placeholder"), "Aide-moi à réparer sa définition.");
  const plain = await mount(Master, { ...base, master: null });
  assert.equal(plain.find("[data-test=board-talk]")!.getAttribute("placeholder"), "Où en est le board ?");
});

test("the conversations are chosen side by side, a new one begun, and the archived ones drawn when asked", async () => {
  const conversations = [talk("master-flux.2"), talk("master-flux", true)];
  const { find, findAll, emitted } = await mount(Master, { ...base, master, conversations, selected: "master-flux.2" });
  const labels = () => findAll("[data-test=board-talk-pick] button").map((b) => b.textContent);
  assert.deepEqual(labels(), ["master-flux.2", "+ Nouvelle conversation"]);
  (findAll("[data-test=board-talk-pick] button")[1] as HTMLElement).click();
  assert.deepEqual(emitted.begin, [[]]);
  const shown = await mount(Master, { ...base, master, conversations, selected: "master-flux.2", archived: true });
  assert.deepEqual(shown.findAll("[data-test=board-talk-pick] button").map((b) => b.textContent), ["master-flux.2", "master-flux (archivée)", "+ Nouvelle conversation"]);
  (shown.findAll("[data-test=board-talk-pick] button")[1] as HTMLElement).click();
  assert.deepEqual(shown.emitted.pick, [["master-flux"]]);
  assert.ok(find("[data-test=board-talk-archived]"));
});

test("the conversation shown is archived from the panel, unless it is archived already or a new one is being begun", async () => {
  const conversations = [talk("master-flux.2"), talk("master-flux", true)];
  const live = await mount(Master, { ...base, master, conversations, selected: "master-flux.2" });
  (live.find("[data-test=board-talk-archive]") as HTMLElement).click();
  assert.deepEqual(live.emitted.archive, [["master-flux.2"]]);
  assert.equal((await mount(Master, { ...base, master, conversations, selected: "master-flux" })).find("[data-test=board-talk-archive]"), null);
  const begun = await mount(Master, { ...base, master: null, conversations, selected: "", fresh: true });
  assert.equal(begun.find("[data-test=board-talk-archive]"), null);
  assert.match(begun.find("[data-test=board-talk-start]")!.textContent!, /Nouvelle conversation/);
});
