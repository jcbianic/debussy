import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardMasters, BoardView } from "../../utils/boards.ts";
import Master from "./Master.vue";

const board = { id: "flux", name: "Le flux", problem: "" } as BoardView;
const master = { id: "s1", name: "master-flux", status: "done", pending: 0 } as BoardMasters[string];
const base = { board, chat: null, now: 0, busy: false, failure: "", open: true, message: "" };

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
