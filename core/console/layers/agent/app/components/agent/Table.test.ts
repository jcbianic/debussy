import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { AssignmentView } from "../../utils/assignments.ts";
import type { Owners } from "../../../../../app/utils/owner.ts";
import type { Schemas } from "~/utils/gateway.gen";
import Table from "./Table.vue";

type SessionView = Schemas["SessionView"];

const session = (o: Partial<SessionView>): SessionView =>
  ({ id: "id-0001", name: "lead-7", status: "running", started_at: "2026-11-09T10:00:00Z", archived: false, ...o }) as SessionView;
const assignment = (o: Partial<AssignmentView>): AssignmentView =>
  ({
    id: 1, key: "assignment:1", name: "lead-7", role: "lead", role_name: "Léa", owner: "ticket:7", owner_name: "Le ticket 7", requester: "director",
    requester_name: "director", title: "Mène le ticket 7", model: "", effort: "", cwd: "", born_at: "2026-11-09T10:00:00Z",
    place: "", place_name: "", thread: "", thread_name: "",
    current: session({}), sessions: 1, cost_usd: 0.5, archived: false, due: false, ...o,
  }) as AssignmentView;
const owners: Owners = { ticket: (ref, name) => ({ icon: "i-lucide-ticket", label: `#${ref} ${name}`, to: `/tickets/${ref}` }) };

test("the columns are Mission, Agent, Pour and Coût, no session nor state apart, and the mission's header explains its state", async () => {
  const { findAll } = await mount(Table, { assignments: [assignment({})] });
  assert.deepEqual(findAll("th").map((th) => th.textContent), ["Mission", "Agent", "Pour", "Coût"]);
  assert.match(findAll("th")[0]!.getAttribute("title")!, /session[\s\S]*seuil[\s\S]*neuve/);
});

test("a mission reads by its title, else by its agent, with its age alone and, when it is, « archivée » under it", async () => {
  const assignments = [assignment({}), assignment({ id: 2, key: "assignment:2", name: "lead-8", title: "", archived: true })];
  const { findAll } = await mount(Table, { assignments, now: Date.now() });
  const [titled, named] = findAll("[data-test=assignment-row]");
  assert.equal(titled!.querySelector("[data-test=assignment-what]")!.textContent, "Mène le ticket 7");
  assert.match(titled!.querySelector("[data-test=assignment-detail]")!.textContent!.trim(), /^il y a \d+ j$/);
  assert.equal(named!.querySelector("[data-test=assignment-what]")!.textContent, "Léa");
  assert.match(named!.querySelector("[data-test=assignment-detail]")!.textContent!, /archivée/);
});

test("a post reads in the reader's language, not by the title it was born with", async () => {
  const kept = assignment({ owner_name: "Boutique", thread: "stage:landing", thread_name: "Atterrissage", title: "Stage Steward de l'état landing" });
  const said = async () => (await mount(Table, { assignments: [kept] })).find("[data-test=assignment-what]")!.textContent;
  assert.equal(await said(), "Garde l'état « Atterrissage » · Boutique");
  assert.equal(await inLanguage("en", said), "Keeps the “Atterrissage” state · Boutique");
});

test("a mission's age is counted to the page's time, not the clock's: the server and the browser draw the same", async () => {
  const { find } = await mount(Table, { assignments: [assignment({})], now: Date.parse("2026-11-09T10:01:30Z") });
  assert.match(find("[data-test=assignment-detail]")!.textContent!, /il y a 1 min/);
});

test("the agent is its name, a link to its page, and its role id is not shown", async () => {
  const { find } = await mount(Table, { assignments: [assignment({ role: "lead-id", role_name: "Léa" })] });
  const link = find("[data-test=assignment-agent]")!;
  assert.equal(link.textContent, "Léa");
  assert.equal(link.getAttribute("href"), "/agents/lead-id");
  assert.doesNotMatch(find("[data-test=assignment-row]")!.textContent!, /lead-id/);
});

test("« Pour » is what the owners shown say, a link when they give one", async () => {
  const assignments = [assignment({ owner: "ticket:89", owner_name: "Repenser l'onglet" }), assignment({ id: 2, key: "assignment:2", owner: "director", owner_name: "director" }), assignment({ id: 3, key: "assignment:3", owner: "assignment:1", owner_name: "lead-1", place: "ticket:89", place_name: "Repenser l'onglet" })];
  const { findAll } = await mount(Table, { assignments, owners });
  const [ticket, director, mission] = findAll("[data-test=assignment-owner]");
  assert.equal(ticket!.textContent!.trim(), "#89 Repenser l'onglet");
  assert.equal(ticket!.querySelector("a")!.getAttribute("href"), "/tickets/89");
  assert.equal(director!.textContent!.trim(), "Directeur");
  assert.equal(director!.querySelector("a"), null);
  assert.equal(mission!.textContent!.trim(), "pour #89 Repenser l'onglet");
  assert.equal(mission!.querySelector("a")!.getAttribute("href"), "/tickets/89");
});

test("the state is its session's status and the mission leads to that session; none yet says so, and a mission due says it starts a new one", async () => {
  const assignments = [assignment({}), assignment({ id: 2, key: "assignment:2", current: null, cost_usd: 0 }), assignment({ id: 3, key: "assignment:3", due: true })];
  const { findAll } = await mount(Table, { assignments });
  const [live, none, due] = findAll("[data-test=assignment-row]");
  assert.equal(live!.querySelector("a[href='/observability/sessions/id-0001']")!.textContent, "Mène le ticket 7");
  assert.equal(live!.querySelector("td:first-child .pill")!.getAttribute("data-tone"), "active", "the status is on the mission's own line");
  assert.equal(live!.querySelectorAll(".pill").length, 1);
  assert.match(live!.textContent!, /0,50\u00a0\$US/);
  assert.doesNotMatch(live!.textContent!, /nouvelle session/);
  assert.match(none!.textContent!, /aucune session encore[\s\S]*0,00\u00a0\$US/);
  assert.match(due!.textContent!, /nouvelle session au prochain tour/);
});

test("on an agent's page the second column is the version it was born of, and the agent is not repeated", async () => {
  const assignments = [{ ...assignment({}), version: 2 }];
  const { findAll, find } = await mount(Table, { assignments, version: true });
  assert.deepEqual(findAll("th").map((th) => th.textContent), ["Mission", "Version", "Pour", "Coût"]);
  assert.match(find("[data-test=assignment-row]")!.textContent!, /v2/);
  assert.equal(find("[data-test=assignment-agent]"), null);
});

test("a mission that changed session at its threshold says which of its sessions is the current one", async () => {
  const assignments = [assignment({ sessions: 3 }), assignment({ id: 2, key: "assignment:2", name: "lead-8" })];
  const { findAll } = await mount(Table, { assignments });
  const [renewed, once] = findAll("[data-test=assignment-row]");
  const said = renewed!.querySelector("[data-test=assignment-renewed]")!;
  assert.equal(said.textContent!.trim(), "3ᵉ session");
  assert.match(said.getAttribute("title")!, /changé de session 2 fois/);
  assert.equal(once!.querySelector("[data-test=assignment-renewed]"), null);
});
