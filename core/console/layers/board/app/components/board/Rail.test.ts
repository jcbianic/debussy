import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDetail } from "../../utils/boards.ts";
import Rail from "./Rail.vue";

const session = (id: string, name: string, archived = false) =>
  ({ id, name, status: "done", role: "", archived } as unknown as BoardDetail["sessions"][number]);
const detail = (master: BoardDetail["master"], sessions: BoardDetail["sessions"]): BoardDetail => ({
  board: {
    id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "id-9", requester_name: "author-flux", start: "todo",
    states: [{ id: "todo", label: "À faire", start: true, sources: null, when: "" }], columns: [], artifacts: [], decisions: [], orchestrator: null,
    master: { model: "", instructions: "" }, repository: "", product: false,
  },
  definition: "", clone: { path: "", present: false, designated: false }, master, sessions,
});

test("its master and the other sessions it owns lead to their pages by their ids, and read by their names", async () => {
  const master = session("m1", "master-flux");
  const { find, findAll } = await mount(Rail, { detail: detail(master, [master, session("a1", "author-flux", true)]), busy: false, failure: "", message: "" });
  assert.equal(find("[data-test=board-master] a")!.getAttribute("href"), "/sessions/m1");
  assert.equal(find("[data-test=board-master] a")!.textContent, "master-flux");
  const others = findAll("[data-test=board-sessions] li");
  assert.deepEqual(others.map((li) => li.querySelector("a")!.getAttribute("href")), ["/sessions/a1"]); // the master is not listed twice
  assert.match(others[0]!.textContent!, /author-flux[\s\S]*archivée/);
  assert.match(find("[data-test=board-facts]")!.textContent!, /author-flux/); // who asked for it, by its name
});

test("without a master, the first message starts it", async () => {
  const { find } = await mount(Rail, { detail: detail(null, []), busy: false, failure: "", message: "" });
  assert.match(find(".board-none")!.textContent!, /premier message le démarre/);
  assert.equal(find("[data-test=board-sessions]"), null);
});
