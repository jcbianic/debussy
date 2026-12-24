import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Attention as Item } from "../../utils/instance.ts";
import Attention from "./Attention.vue";

const facts = { act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], connectors: [], agents: [], names: [], ledger: 0, reads: 0 };
const item = (over: object): Item => ({ ...facts, ...over }) as unknown as Item;
const behind = item({ kind: "behind", tone: "warn", by: "tag", count: 1, latest: "0.2.0", running: "0.1.0", updatable: true, act: "update" });
const changed = item({ kind: "changed", tone: "info", act: "restart", changes: [{ field: "name", running: "A", defined: "B", running_off: [], defined_off: [], reconfigured: false }] });
const paused = item({ kind: "paused", tone: "warn" });
const none = item({ kind: "no_session", tone: "info", act: "start" });
const button = (find: (s: string) => Element | null, act: string) => find(`[data-test=attention-act-${act}]`) as HTMLButtonElement;

test("each thing that waits is a tinted line, in the order given, with its act when it has one", async () => {
  const { find, findAll } = await mount(Attention, { items: [behind, paused, changed], busy: "", clock: () => 0 });
  assert.deepEqual(findAll("li").map((li) => [li.getAttribute("data-test"), li.getAttribute("data-tone")]),
    [["attention-behind", "warn"], ["attention-paused", "warn"], ["attention-changed", "info"]]);
  assert.match(find("[data-test=attention-changed]")!.textContent!, /name : A → B/);
  assert.equal(find("[data-test=attention-paused] button"), null);
  assert.equal(find(".pill")!.textContent, "3");
});

test("an act that restarts everything asks a second click, which can be cancelled", async () => {
  const { find, emitted } = await mount(Attention, { items: [changed], busy: "", clock: () => 0 });
  button(find, "restart").click();
  await Promise.resolve();
  assert.equal(emitted.act, undefined);
  assert.equal(button(find, "restart").textContent, "Confirmer le redémarrage");
  (find("[data-test=attention-cancel]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal(button(find, "restart").textContent, "Redémarrer pour l'appliquer");
  button(find, "restart").click();
  await Promise.resolve();
  button(find, "restart").click();
  assert.deepEqual(emitted.act, [["restart"]]);
});

test("another act goes at once; the act under way is busy", async () => {
  const { find, emitted, set } = await mount(Attention, { items: [none], busy: "", clock: () => 0 });
  button(find, "start").click();
  assert.deepEqual(emitted.act, [["start"]]);
  await set({ busy: "start" });
  assert.equal(button(find, "start").disabled, true);
});

test("nothing waits: it says so", async () => {
  const { find } = await mount(Attention, { items: [], busy: "", clock: () => 0 });
  assert.equal(find("[data-test=attention-none]")!.textContent, "Rien ne vous attend.");
  assert.equal(find(".pill"), null);
});

test("a line held by the machine is a warning line, with the reason the queue gave and nothing to press", async () => {
  const held = item({ kind: "queue_held", tone: "warn", why: "machine saturée : cpu 91 % : en attente" });
  const { find } = await mount(Attention, { items: [held], busy: "", clock: () => 0 });
  assert.equal(find("[data-test=attention-queue_held]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=attention-queue_held]")!.textContent ?? "", /retenue par la machine.*cpu 91 %/);
  assert.equal(find("[data-test=attention-queue_held] button"), null);
});

test("a reached budget is a warning line with nothing to press: the Director lifts it in the Sessions' rail", async () => {
  const budget = item({ kind: "budget", tone: "warn" });
  const { find } = await mount(Attention, { items: [budget], busy: "", clock: () => 0 });
  assert.equal(find("[data-test=attention-budget]")!.getAttribute("data-tone"), "warn");
  assert.match(find("[data-test=attention-budget]")!.textContent ?? "", /Budget atteint/);
  assert.equal(find("[data-test=attention-budget] button"), null);
});

test("avatars changed in their source are one line, which leads to the library's updates and carries no choice", async () => {
  const moved = item({ kind: "template_changed", tone: "info", act: "library", count: 2, names: ["bach.png", "liszt.jpg"] });
  const { find, findAll, emitted } = await mount(Attention, { items: [moved], busy: "", clock: () => 0 });
  assert.deepEqual(findAll("li").map((li) => li.getAttribute("data-test")), ["attention-template_changed"]);
  assert.match(find("[data-test=attention-template_changed]")!.textContent!, /2 avatars ont changé dans leur source : bach\.png, liszt\.jpg/);
  assert.equal(find("img"), null);
  assert.equal(find("[data-test=avatar-replace]"), null);
  assert.equal(button(find, "library").textContent, "Voir les mises à jour");
  button(find, "library").click();
  assert.deepEqual(emitted.act, [["library"]]);
});

const agent = (id: string, title = "") => ({ id, name: id.toUpperCase(), title, description: title ? `${title}.` : "" });
const trouble = (server: string, status: string, ids: string[], kind = "local", command = "") => ({ server, status, kind, command, agents: ids.map((i) => agent(i)) });
const failed = item({
  kind: "mcp_failed", tone: "bad",
  connectors: [trouble("github", "failed", ["lead", "scout"]), trouble("notes", "needs-auth", ["lead"]), trouble("slack", "needs-auth", ["lead"], "remote", "debussy account login --mcp slack")],
});
const unrestricted = item({ kind: "mcp_unrestricted", tone: "info", act: "agents", count: 2, agents: [agent("lead"), agent("scout")] });

test("a connector line names its agents, each a link to its page, once", async () => {
  const { find, findAll } = await mount(Attention, { items: [failed], busy: "", clock: () => 0 });
  const links = findAll("[data-test=attention-mcp_failed] a[data-test=attention-agent]");
  assert.deepEqual(links.map((l) => [l.getAttribute("href"), l.textContent]), [["/agents/lead", "LEAD"], ["/agents/scout", "SCOUT"]]);
  assert.match(find("[data-test=attention-mcp_failed]")!.textContent!, /github, notes, slack/);
});

test("393:C7 an agent a line cites says its title after its link", async () => {
  const lead = trouble("github", "failed", []);
  lead.agents = [agent("lead", "Cheffe"), agent("scout")];
  const { findAll } = await mount(Attention, { items: [item({ kind: "mcp_failed", tone: "bad", connectors: [lead] })], busy: "", clock: () => 0 });
  const rows = findAll("[data-test=attention-mcp_failed] .instance-attention__agents li");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=role]")?.textContent ?? null), ["Cheffe", null]);
  assert.equal(rows[0]!.querySelector("[data-test=role]")!.getAttribute("title"), "Cheffe.");
});

test("352:C3 a server that needs a login shows the gateway's command, a server that only failed or starts a command none, and Copy emits it", async () => {
  const { find, findAll, emitted } = await mount(Attention, { items: [failed], busy: "", clock: () => 0 });
  assert.deepEqual(findAll("[data-test=attention-command]").map((c) => c.textContent), ["debussy account login --mcp slack"]);   // github only failed, notes starts a command: none
  (find("[data-test=attention-copy]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["debussy account login --mcp slack"]]);
  assert.match(find("[data-test=attention-copy]")!.getAttribute("aria-label") ?? "", /slack/);
});

test("the agents that still get the account's connectors lead to the table of agents", async () => {
  const { find, findAll, emitted } = await mount(Attention, { items: [unrestricted], busy: "", clock: () => 0 });
  assert.equal(findAll("[data-test=attention-mcp_unrestricted] a[data-test=attention-agent]").length, 2);
  (find("[data-test=attention-act-agents]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.act, [["agents"]]);
});

test("343:C1 repo_behind offers to copy the module Git's command, as it came; repo_ahead is info and offers none", async () => {
  const behindRepo = item({ kind: "repo_behind", tone: "warn", count: 3, source: "origin/main", command: "git -C '/my folder' pull --rebase" });
  const ahead = item({ kind: "repo_ahead", tone: "info", count: 1 });
  const { find, findAll, emitted } = await mount(Attention, { items: [behindRepo, ahead], busy: "", clock: () => 0 });
  assert.deepEqual(findAll("[data-test=attention]  li[data-test^=attention-repo]").map((r) => [r.getAttribute("data-test"), r.getAttribute("data-tone")]), [["attention-repo_behind", "warn"], ["attention-repo_ahead", "info"]]);
  assert.match(find("[data-test=attention-repo_behind]")!.textContent!, /Le dépôt de l'instance a 3 commits[\s\S]*origin\/main/);
  assert.deepEqual(findAll("[data-test=attention-command]").map((c) => c.textContent), ["git -C '/my folder' pull --rebase"]);
  (find("[data-test=attention-copy]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["git -C '/my folder' pull --rebase"]]);
  assert.equal(find("[data-test=attention-repo_ahead] [data-test=attention-command]"), null);
});

test("what waits is not read yet: neither nothing, nor how many", async () => {
  const { find, set } = await mount(Attention, { items: undefined, busy: "", clock: () => 0 });
  assert.equal(find("[data-test=attention-none]")!.textContent, "…");
  assert.equal(!!find(".pill"), false);
  await set({ items: [] });
  assert.equal(find("[data-test=attention-none]")!.textContent, "Rien ne vous attend.");
});
