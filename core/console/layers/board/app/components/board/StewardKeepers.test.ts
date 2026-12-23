import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import StewardKeepers from "./StewardKeepers.vue";

const keeper = (name: string, status: string, more = {}) => ({ name, session: name, status, cost_usd: 2.1, last_said: "", last_card: 0, cards: [], ...more });
const entry = (more = {}) => ({ status: "running", keepers: [keeper("task-1", "running", { last_card: 57, cards: [{ id: 57 }, { id: 46 }] }), keeper("task-2", "idle", { last_said: "Relancé.", cards: [{ id: 58 }] }), keeper("task-3", "failed")], ...more }) as unknown as BoardStewardState;
const text = (el: Element | null): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el!); return out.filter(Boolean).join(" ").replace(/ ([,.])/g, "$1"); };

test("a line per keeper: what it is doing, the cards it keeps and its cost", async () => {
  const { findAll } = await mount(StewardKeepers, { entry: entry(), chosen: "", target: "task-1", now: 0 });
  const rows = findAll("[data-test=steward-keepers] li").map(text);
  assert.equal(rows.length, 3);
  assert.match(rows[0]!, /task-1 traite n° 57 2 cartes 2,10\u00a0\$US/);
  assert.match(rows[1]!, /task-2 au repos · « Relancé\. » 1 carte 2,10\u00a0\$US/);
  assert.match(rows[2]!, /task-3 en échec 0 carte/);
});

test("the one talked to is marked, and a suspended post's keepers rest with it", async () => {
  const { findAll, set } = await mount(StewardKeepers, { entry: entry(), chosen: "", target: "task-2", now: 0 });
  assert.equal(findAll("[data-test=steward-keepers] .icon-s").length, 1);
  assert.ok(findAll("[data-test=steward-keepers] li")[1]!.querySelector(".icon-s"));
  await set({ entry: entry({ status: "off" }) });
  assert.match(text(findAll("[data-test=steward-keepers] li")[0]!), /suspendu avec le poste/);
});

test("a click chooses a keeper; the chosen one is pressed", async () => {
  const { find, emitted } = await mount(StewardKeepers, { entry: entry(), chosen: "task-2", target: "task-2", now: 0 });
  assert.equal(find("[data-test=steward-keeper-task-2]")!.getAttribute("aria-pressed"), "true");
  assert.equal(find("[data-test=steward-keeper-task-1]")!.getAttribute("aria-pressed"), "false");
  (find("[data-test=steward-keeper-task-1]") as HTMLElement).click();
  assert.deepEqual(emitted.choose, [["task-1"]]);
});
