import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentVersion } from "../../utils/assignments.ts";
import Versions from "./Versions.vue";

const version = (o: Partial<AgentVersion>): AgentVersion =>
  ({ number: 1, fingerprint: "639cbd5514c0", since: "2026-11-09T10:00:00Z", declared: false, assignments: 2, cost_usd: 0.25, ...o }) as AgentVersion;

test("each version shows its number, when it was first born, its assignments always with their cost, and the one declared now", async () => {
  const { findAll } = await mount(Versions, { at: { page: 1, size: 50 }, versions: [version({ number: 2, declared: true, assignments: 1, cost_usd: 0, fingerprint: "a599e7d3c121" }), version({})] });
  const [now, then] = findAll("[data-test=agent-version]");
  assert.match(now!.textContent!, /v2[\s\S]*déclarée[\s\S]*a599e7d3c121[\s\S]*1[\s\S]*0,00\u00a0\$US/);
  assert.match(then!.textContent!, /v1[\s\S]*639cbd5514c0[\s\S]*2[\s\S]*0,25\u00a0\$US/);
  assert.doesNotMatch(then!.textContent!, /déclarée/);
});

const mission = (id: number) => ({ id, key: `assignment:${id}`, name: `lead-${id}`, role: "lead", owner: "ticket:7", place: "", place_name: "", thread: "", thread_name: "", owner_name: "ticket:7", requester: "", requester_name: "", title: "", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z", current: { id: `id-000${id}`, name: `lead-${id}`, status: "done", started_at: "2026-11-09T10:00:00Z", archived: false }, sessions: 1, cost_usd: 0.1, archived: false, version: 2 });
const both = [
  version({ number: 2, declared: true, assignments: 3, cost_usd: 0.5, fingerprint: "a599e7d3c121", instructions: "Tu mènes.\nTu relis.", skills: ["tdd"], allowed_tools: ["Read"], disallowed_tools: null }),
  version({ instructions: "Tu mènes.\nTu rends compte.", skills: ["review"], allowed_tools: null, disallowed_tools: ["WebFetch"] }),
];
const detail = { versions: both, open: 2, at: { page: 1, size: 50 } };

test("a version of the list opens on a click on its row", async () => {
  const { findAll, emitted } = await mount(Versions, { versions: both, open: null, at: detail.at });
  (findAll("[data-test=agent-version]")[1] as HTMLElement).click();
  assert.deepEqual(emitted.open?.[0], [1]);
});

test("the open version shows its figures and its missions, each leading to its session, and no list", async () => {
  const { find, findAll, unfold } = await mount(Versions, { ...detail, missions: { assignments: [mission(8), mission(7)], total: 3 } });
  await unfold();
  assert.equal(findAll("[data-test=agent-version]").length, 0);
  assert.match(find("[data-test=version-detail]")!.textContent!, /v2[\s\S]*déclarée[\s\S]*a599e7d3c121[\s\S]*3[\s\S]*0,50\u00a0\$US/);
  assert.equal(findAll("[data-test=assignment-row]").length, 2);
  assert.equal(find("a[href^='/observability/']")!.getAttribute("href"), "/observability/sessions/id-0008");
});

test("the way back to the list is one gesture", async () => {
  const { find, emitted } = await mount(Versions, { ...detail, missions: { assignments: [mission(8)], total: 1 } });
  (find("[data-test=version-back]") as HTMLElement).click();
  assert.equal(emitted.close?.length, 1);
});

test("while the missions are read, a skeleton; unreadable, a notice", async () => {
  const read = async (props: object) => { const it = await mount(Versions, { ...detail, ...props }); await it.unfold(); return it; };
  assert.ok((await read({})).find("[data-test=missions-skeleton]"));
  assert.ok((await read({ error: true })).find("[data-test=missions-unreadable]"));
});

test("an address naming a version the agent never had falls back to the list", async () => {
  const { findAll, emitted } = await mount(Versions, { versions: both, open: 9, at: detail.at });
  assert.equal(findAll("[data-test=agent-version]").length, 2);
  assert.equal(emitted.close, undefined);
});

test("each row of the list ends on a chevron that says it opens, with no label in the header", async () => {
  const { find, findAll } = await mount(Versions, { versions: both, open: null, at: detail.at });
  const rows = findAll("[data-test=agent-version]");
  for (const row of rows) assert.ok(row.querySelector("td:last-child button[data-test=version-open][aria-label]"), "a chevron ends the row, a button that says what it opens");
  assert.equal(find("thead th:last-child")!.textContent!.trim(), "");
  assert.equal(findAll("[data-test=version-open]").length, rows.length);
});

test("the open version reads its instructions and its permissions", async () => {
  const { find } = await mount(Versions, { ...detail, missions: { assignments: [], total: 0 } });
  const text = find("[data-test=version-instructions]")!.textContent!;
  assert.match(text, /Tu mènes\./);
  assert.match(text, /Tu relis\./);
  const perms = find("[data-test=version-permissions]")!.textContent!;
  assert.match(perms, /tdd/);
  assert.match(perms, /Read/);
});

test("it says what changed since the previous version: lines removed and added, permissions gained and lost", async () => {
  const { find, findAll } = await mount(Versions, { ...detail, missions: { assignments: [], total: 0 } });
  assert.deepEqual(findAll("[data-test=version-diff] [data-kind=del], [data-test=version-diff] [data-kind=add]").map((l) => l.textContent!.trim()), ["- Tu rends compte.", "+ Tu relis."], "the line removed, then the one added");
  const changes = find("[data-test=version-changes]")!.textContent!;
  assert.match(changes, /tdd/);
  assert.match(changes, /review/);
  assert.match(changes, /WebFetch/);
});

test("the first version has nothing before it to differ from", async () => {
  const { find } = await mount(Versions, { versions: both, open: 1, at: detail.at, missions: { assignments: [], total: 0 } });
  assert.match(find("[data-test=version-changes]")!.textContent!, /première version/i);
  assert.equal(find("[data-test=version-diff]"), null);
});

test("the missions of the version come under the instructions, folded", async () => {
  const { find } = await mount(Versions, { ...detail, missions: { assignments: [mission(8)], total: 1 } });
  const fold = find("[data-test=version-missions]")!;
  assert.ok(fold, "a fold of the missions");
  assert.equal(fold.getAttribute("data-open"), null);
});

test("the missions of one version leave out the version column, all the same", async () => {
  const { findAll, unfold } = await mount(Versions, { ...detail, missions: { assignments: [mission(8)], total: 1 } });
  await unfold();
  assert.deepEqual(findAll("[data-test=assignments] thead th").map((th) => th.textContent!.trim()), ["Mission", "Pour", "Coût"]);
});

test("the head of what changed counts the lines and permissions added and removed", async () => {
  const { find } = await mount(Versions, { ...detail, missions: { assignments: [], total: 0 } });
  assert.match(find("[data-test=version-changes] .fold__head")!.textContent!, /v1[\s\S]*\+3[\s\S]*−3/);
});
