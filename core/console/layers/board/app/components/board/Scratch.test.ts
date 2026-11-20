import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardView, BoardMaster } from "../../utils/boards.ts";
import Master from "./Master.vue";

const board = { id: "flux", name: "Le flux", problem: "" } as BoardView;
const master = { id: "s1", name: "master-flux", status: "done", pending: 0 } as BoardMaster;

test("PROBE: text filled in the composer shown while the conversation is read is lost when it is swapped", async () => {
  let model = "";
  const { find, set } = await mount(Master, { board, chat: null, now: 0, busy: false, failure: "", open: true, message: "", conversations: [], selected: "master-flux", fresh: false, archived: false, master,
    "onUpdate:message": (v: string) => { model = v; } });
  const old = find("[data-test=board-talk]") as HTMLTextAreaElement;
  // the chat arrives (the read answered) while the Director is filling
  await set({ chat: { runs: [], pending: [], items: [] } });
  const now = find("[data-test=board-talk]") as HTMLTextAreaElement;
  console.log("PROBE same element after swap:", old === now, "| old still in DOM:", old.isConnected);
  old.value = "Où en est le flux ?"; old.dispatchEvent(new Event("input", { bubbles: true }));
  console.log("PROBE model after input on the replaced textarea:", JSON.stringify(model));
  assert.ok(true);
});
