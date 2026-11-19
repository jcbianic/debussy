import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardConversation, BoardDetail, BoardMaster } from "../../utils/boards.ts";
import MasterRail from "./MasterRail.vue";

const NOW = Date.parse("2026-01-01T12:00:00Z");
const session = (id: string, name: string, status = "done") => ({ id, name, status, pending: 0, role: "", archived: false }) as unknown as BoardMaster;
const conversation = (name: string, born_at: string, archived = false) =>
  ({ name, title: name, born_at, archived, current: session(`id-${name}`, name, "running") }) as unknown as BoardConversation;
const detail = (master: BoardMaster | null, conversations: BoardConversation[]) => ({ board: { id: "flux", master: { function: "board-master", agents: [] } }, master, conversations }) as unknown as BoardDetail;

test("the master leads the rail: its page, its status, then its three most recent conversations that are not archived, each with its age", async () => {
  const master = session("m1", "master-flux");
  const talks = [conversation("master-flux.4", "2026-01-01T11:55:00Z"), conversation("master-flux.3", "2026-01-01T10:00:00Z", true),
    conversation("master-flux.2", "2025-12-30T12:00:00Z"), conversation("master-flux", "2025-12-25T12:00:00Z"), conversation("master-flux.0", "2025-12-01T12:00:00Z")];
  const { find, findAll } = await mount(MasterRail, { detail: detail(master, talks), now: NOW });
  assert.equal(find("[data-test=board-master] a")!.getAttribute("href"), "/observability/sessions/m1");
  const rows = findAll("[data-test=board-conversation]");
  assert.deepEqual(rows.map((r) => r.querySelector(".board-conversation__name")!.textContent), ["master-flux.4", "master-flux.2", "master-flux"]);
  assert.match(rows[0]!.textContent!, /running/);
  assert.match(rows[0]!.textContent!, /il y a 5 min/);
  assert.match(rows[1]!.textContent!, /il y a 2 j/);
});

test("a conversation of the rail asks to be shown, and « Nouvelle conversation » to begin another", async () => {
  const { find, findAll, emitted } = await mount(MasterRail, { detail: detail(session("m1", "master-flux"), [conversation("master-flux", "2026-01-01T11:00:00Z")]), now: NOW });
  (findAll("[data-test=board-conversation]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.pick, [["master-flux"]]);
  (find("[data-test=board-conversation-new]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.begin, [[]]);
});

test("without a master, the rail says so, and still offers a new conversation: its first message makes it born", async () => {
  const { find } = await mount(MasterRail, { detail: detail(null, []), now: NOW });
  assert.match(find(".board-none")!.textContent!, /Pas encore de master/);
  assert.equal(find("[data-test=board-conversation]"), null);
  assert.ok(find("[data-test=board-conversation-new]"));
  assert.equal(find("[data-test=board-tell]"), null);   // the composer is in the panel alone
});

test("when an agent plays the master, its persona is above its session", async () => {
  const master = session("m1", "master-flux");
  const ravel = { id: "lead", name: "Ravel", has_face: false };
  const withOne = await mount(MasterRail, { detail: detail(master, []), now: NOW, persona: ravel });
  assert.match(withOne.find(".persona__head")!.textContent!, /Ravel/);
  assert.equal(withOne.find(".persona__body [data-test=board-master] a")!.getAttribute("href"), "/observability/sessions/m1");
  const without = await mount(MasterRail, { detail: detail(master, []), now: NOW, persona: null });
  assert.equal(without.find("[data-test=persona]"), null);
  assert.equal(without.find("[data-test=board-master] a")!.textContent, "master-flux");
});

test("a board without a master, a post's, has no Master section to speak in", async () => {
  const d = detail(null, []);
  const { find } = await mount(MasterRail, { detail: { ...d, board: { ...d.board, master: null } }, now: NOW });
  assert.equal(find("[data-test=board-conversation-new]"), null);
  assert.equal(find(".board-none"), null);
});

test("each conversation of the rail shows its title first, then its technical name and its age in small", async () => {
  const titled = { ...conversation("master-flux.2", "2026-01-01T11:00:00Z"), title: "Master du board flux" } as BoardConversation;
  (titled.current as unknown as { title: string }).title = "Les cartes bloquées";
  const { find } = await mount(MasterRail, { detail: detail(session("m1", "master-flux"), [titled]), now: NOW });
  const row = find("[data-test=board-conversation]")!;
  assert.equal(row.querySelector(".board-conversation__name")!.textContent, "Les cartes bloquées");
  assert.match(row.querySelector("small")!.textContent!, /master-flux\.2.*il y a 1 h/);
  const facts = row.querySelector(".board-conversation__facts")!;   // beneath the title, not beside it
  assert.ok(facts.querySelector(".board-conversation__name") === null && facts.contains(row.querySelector("small")));
  assert.match(facts.textContent!, /running/);
});
