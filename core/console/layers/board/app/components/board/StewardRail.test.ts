import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardConversation, BoardSteward } from "../../utils/boardTeam.ts";
import type { BoardDetail } from "../../utils/boards.ts";
import StewardRail from "./StewardRail.vue";

const NOW = Date.parse("2026-01-01T12:00:00Z");
const session = (id: string, name: string, status = "done") => ({ id, name, status, pending: 0, role: "", archived: false }) as unknown as BoardSteward;
const conversation = (name: string, born_at: string, archived = false) =>
  ({ name, title: name, born_at, archived, current: session(`id-${name}`, name, "running") }) as unknown as BoardConversation;
const detail = (steward: BoardSteward | null, conversations: BoardConversation[]) => ({ board: { id: "flux", steward: { function: "board-steward", agents: [] } }, steward, conversations }) as unknown as BoardDetail;

/** The rail takes its conversations as a prop (the page reads them apart from the detail): `detail()` carries them here for the cases' sake. */
const mountRail = (props: { detail: BoardDetail; now: number; persona?: unknown; folded?: boolean }) =>
  mount(StewardRail, { ...props, conversations: (props.detail as unknown as { conversations: BoardConversation[] }).conversations } as never);

test("the steward leads the rail: its page, its status, then its three most recent conversations that are not archived, each with its age", async () => {
  const steward = session("m1", "steward-flux");
  const talks = [conversation("steward-flux.4", "2026-01-01T11:55:00Z"), conversation("steward-flux.3", "2026-01-01T10:00:00Z", true),
    conversation("steward-flux.2", "2025-12-30T12:00:00Z"), conversation("steward-flux", "2025-12-25T12:00:00Z"), conversation("steward-flux.0", "2025-12-01T12:00:00Z")];
  const { find, findAll } = await mountRail( { detail: detail(steward, talks), now: NOW });
  assert.equal(find("[data-test=board-steward] a")!.getAttribute("href"), "/observability/sessions/m1");
  const rows = findAll("[data-test=board-conversation]");
  assert.deepEqual(rows.map((r) => r.querySelector(".board-conversation__name")!.textContent), ["steward-flux.4", "steward-flux.2", "steward-flux"]);
  assert.match(rows[0]!.textContent!, /running/);
  assert.match(rows[0]!.textContent!, /il y a 5 min/);
  assert.match(rows[1]!.textContent!, /il y a 2 j/);
});

test("a conversation of the rail asks to be shown, and « Nouvelle conversation » to begin another", async () => {
  const { find, findAll, emitted } = await mountRail( { detail: detail(session("m1", "steward-flux"), [conversation("steward-flux", "2026-01-01T11:00:00Z")]), now: NOW });
  (findAll("[data-test=board-conversation]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.pick, [["steward-flux"]]);
  (find("[data-test=board-conversation-new]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.begin, [[]]);
});

test("without a steward, the rail says so, and still offers a new conversation: its first message makes it born", async () => {
  const { find } = await mountRail( { detail: detail(null, []), now: NOW });
  assert.match(find(".board-none")!.textContent!, /Pas encore de Steward/);
  assert.equal(find("[data-test=board-conversation]"), null);
  assert.ok(find("[data-test=board-conversation-new]"));
  assert.equal(find("[data-test=board-tell]"), null);   // the composer is in the panel alone
});

test("when an agent plays the steward, its persona is above its session", async () => {
  const steward = session("m1", "steward-flux");
  const ravel = { id: "lead", name: "Ravel", has_face: false };
  const withOne = await mountRail( { detail: detail(steward, []), now: NOW, persona: ravel });
  assert.match(withOne.find(".persona__head")!.textContent!, /Ravel/);
  assert.equal(withOne.find(".persona__body [data-test=board-steward] a")!.getAttribute("href"), "/observability/sessions/m1");
  const without = await mountRail( { detail: detail(steward, []), now: NOW, persona: null });
  assert.equal(without.find("[data-test=persona]"), null);
  assert.equal(without.find("[data-test=board-steward] a")!.textContent, "steward-flux");
});

test("the persona's role is in the meta of its line, nothing when it has none", async () => {
  const props = { detail: detail(session("m1", "steward-flux"), []), now: NOW };
  const withRole = await mountRail( { ...props, persona: { id: "lead", name: "Ravel", has_face: false, title: "Product Owner", description: "" } });
  assert.equal(withRole.find("[data-test=role]")!.textContent, "Product Owner");
  const bare = await mountRail( { ...props, persona: { id: "lead", name: "Ravel", has_face: false, title: "", description: "" } });
  assert.equal(bare.find("[data-test=role]"), null);
});

test("a board without a steward, a post's, has no Steward section to speak in", async () => {
  const d = detail(null, []);
  const { find } = await mountRail( { detail: { ...d, board: { ...d.board, steward: null } }, now: NOW });
  assert.equal(find("[data-test=board-conversation-new]"), null);
  assert.equal(find(".board-none"), null);
});

test("each conversation of the rail shows its title first, then its technical name and its age in small", async () => {
  const titled = { ...conversation("steward-flux.2", "2026-01-01T11:00:00Z"), title: "Steward du board flux" } as BoardConversation;
  (titled.current as unknown as { title: string }).title = "Les cartes bloquées";
  const { find } = await mountRail( { detail: detail(session("m1", "steward-flux"), [titled]), now: NOW });
  const row = find("[data-test=board-conversation]")!;
  assert.equal(row.querySelector(".board-conversation__name")!.textContent, "Les cartes bloquées");
  assert.match(row.querySelector("small")!.textContent!, /steward-flux\.2.*il y a 1 h/);
  const facts = row.querySelector(".board-conversation__facts")!;   // beneath the title, not beside it
  assert.ok(facts.querySelector(".board-conversation__name") === null && facts.contains(row.querySelector("small")));
  assert.match(facts.textContent!, /running/);
});

test("on its definition's page the steward's fold is called by its name, counts its conversations and starts folded; elsewhere it keeps its title and stays open", async () => {
  const talks = [conversation("steward-flux.2", "2026-01-01T11:00:00Z"), conversation("steward-flux", "2026-01-01T10:00:00Z")];
  const persona = { id: "r1", name: "Ravel", has_face: false };
  const here = await mountRail( { detail: detail(session("m1", "steward-flux"), talks), now: NOW, persona, folded: true });
  assert.equal(here.find("[data-test=board-rail-steward] .fold__title")!.textContent, "Ravel");
  assert.equal(here.find("[data-test=board-rail-steward]")!.hasAttribute("data-open"), false);
  assert.equal(here.find("[data-test=board-rail-steward] .fold__count, [data-test=board-rail-steward] b")!.textContent, "2");
  const elsewhere = await mountRail( { detail: detail(session("m1", "steward-flux"), talks), now: NOW, persona });
  assert.equal(elsewhere.find("[data-test=board-rail-steward] .fold__title")!.textContent, "Steward");
  assert.equal(elsewhere.find("[data-test=board-rail-steward]")!.hasAttribute("data-open"), true);
});
