import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardAgent } from "../../utils/cardRail.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import RailAgents from "./RailAgents.vue";

const sess = (id: string, name: string, archived = false) => ({ id, name, status: "terminée", started_at: "2026-11-19T10:00:00Z", archived });
const agents = [
  { id: "card-handler", name: "Ravel", has_face: false, session: "s1", status: "running", interventions: 2, sessions: [sess("s1", "card-1"), sess("s0", "card-1-avant")] },
  { id: "steward", name: "Bach", has_face: false, session: "s2", status: "terminée", interventions: 1, sessions: [sess("s2", "steward-1")] },
] as unknown as CardAgent[];
const props = (more: Record<string, unknown> = {}) => ({ agents, busy: false, failure: "", told: "", ...more });

test("each agent that intervened is a face with its name, its role and its interventions, and its status", async () => {
  const { find, findAll } = await mount(RailAgents, props());
  assert.equal(findAll("[data-test^=rail-agent-]").length, 2);
  const first = find("[data-test=rail-agent-card-handler]")!;
  assert.match(first.textContent!, /Ravel/);
  assert.match(first.textContent!, /2 interventions/);
  assert.doesNotMatch(first.textContent!, /card-handler/);
  assert.match(find("[data-test=rail-agent-steward]")!.textContent!, /1 intervention(?!s)/);
  assert.equal(find("[data-test=rail-agent-steward] .pill")!.textContent, "terminée");
  assert.equal(find("[data-test=rail-talk]"), null);
});

test("the handler that awaits says so on its own line, and the others do not (UX 36)", async () => {
  const { find } = await mount(RailAgents, props({ handler: "card-handler", awaits: true }));
  assert.equal(find("[data-test=rail-agent-card-handler] [data-test=rail-agent-awaits]")!.textContent, "vous attend");
  assert.equal(!!find("[data-test=rail-agent-steward] [data-test=rail-agent-awaits]"), false);
  const other = await mount(RailAgents, props({ handler: "card-handler", awaits: true, other: "Camille" }));
  assert.match(other.find("[data-test=rail-agent-awaits]")!.textContent!, /Camille/);
  assert.equal(!!(await mount(RailAgents, props({ handler: "card-handler" }))).find("[data-test=rail-agent-awaits]"), false);
});

test("in English the handler's line reads « waiting for you » (UX 36)", () => inLanguage("en", async () => {
  const { find } = await mount(RailAgents, props({ handler: "card-handler", awaits: true }));
  assert.equal(find("[data-test=rail-agent-awaits]")!.textContent, "waiting for you");
}));

test("a session's status is a word of the catalogue, on the agent's line as on its sessions (UX 36)", async () => {
  for (const [status, word] of [["done", "terminée"], ["failed", "en échec"], ["running", "en cours"]] as const) {
    const said = [{ ...agents[0]!, sessions: [{ ...agents[0]!.sessions[0]!, status }] }] as unknown as CardAgent[];
    const { find, set } = await mount(RailAgents, props({ agents: said }));
    (find("[data-test=sessions-toggle-card-handler]") as HTMLButtonElement).click();
    await set({});
    assert.equal(find("[data-test=rail-agent-card-handler] [data-test=status]")!.textContent, word);
    assert.equal(find("[data-test=sessions-of-card-handler] [data-test=status]")!.textContent, word);
  }
});

test("an agent with a role shows it under its name and in its tooltip, one without shows nothing", async () => {
  const withRole = agents.map((a, i) => (i ? a : { ...a, title: "Product Owner", description: "Tient le cap." })) as CardAgent[];
  const { find } = await mount(RailAgents, props({ agents: withRole }));
  const first = find("[data-test=rail-agent-card-handler]")!;
  assert.equal(first.querySelector("[data-test=role]")!.textContent, "Product Owner");
  assert.equal(first.getAttribute("title"), "Parler à Ravel (Product Owner) de cette carte");
  assert.equal(find("[data-test=rail-agent-steward] [data-test=role]"), null);
  assert.equal(find("[data-test=rail-agent-steward]")!.getAttribute("title"), "Parler à Bach de cette carte");
});

test("a click chooses an agent and a message begins the conversation with it, once; a second click puts it back", async () => {
  const { find, set, emitted } = await mount(RailAgents, props());
  (find("[data-test=rail-agent-steward]") as HTMLButtonElement).click();
  await set({});
  assert.match(find("[data-test=rail-talk]")!.textContent!, /Conversation avec Bach/);
  const send = find("[data-test=rail-talk] button[type=submit]") as HTMLButtonElement;
  assert.ok(send.disabled);
  const text = find("[data-test=rail-talk-text]") as HTMLTextAreaElement;
  text.value = "  Où en es-tu ?  ";
  text.dispatchEvent(new Event("input"));
  await set({});
  find("[data-test=rail-talk] [data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.talk, [[{ agent: "steward", text: "Où en es-tu ?" }]]);
  (find("[data-test=rail-agent-steward]") as HTMLButtonElement).click();
  await set({});
  assert.equal(find("[data-test=rail-talk]"), null);
});

test("sent, the box is empty and leads to the conversation on the agent's page; refused, the text stays with its reason", async () => {
  const { find, set } = await mount(RailAgents, props());
  (find("[data-test=rail-agent-steward]") as HTMLButtonElement).click();
  await set({});
  const text = () => find("[data-test=rail-talk-text]") as HTMLTextAreaElement;
  text().value = "Salut";
  text().dispatchEvent(new Event("input"));
  await set({ busy: true });
  await set({ busy: false, failure: "l'agent ne se converse pas" });
  assert.equal(text().value, "Salut");
  assert.match(find("[data-test=rail-talk-failure]")!.textContent!, /ne se converse pas/);
  assert.equal(find("[data-test=rail-talk-open]"), null);
  await set({ busy: true, failure: "" });
  await set({ busy: false, told: "steward" });
  assert.equal(text().value, "");
  assert.equal(find("[data-test=rail-talk-open]")!.getAttribute("href"), "/agents/steward");
});

test("with no agent yet, it says so", async () => {
  const { find } = await mount(RailAgents, props({ agents: [] }));
  assert.ok(find("[data-test=rail-no-agent]"));
});

test("« Converser » beside each agent chooses it, the same box as a click on it, and keeps it chosen on a second press", async () => {
  const { find, findAll, set } = await mount(RailAgents, props());
  assert.deepEqual(findAll("[data-test=talk-button]").map((b) => b.getAttribute("aria-label")), ["Converser avec Ravel", "Converser avec Bach"]);
  (findAll("[data-test=talk-button]")[1] as HTMLButtonElement).click();
  await set({});
  assert.match(find("[data-test=rail-talk]")!.textContent!, /Conversation avec Bach/);
  (findAll("[data-test=talk-button]")[1] as HTMLButtonElement).click();
  await set({});
  assert.match(find("[data-test=rail-talk]")!.textContent!, /Conversation avec Bach/);
});

test("a file dropped in the box goes with the message, and files alone begin the conversation", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, set, emitted } = await mount(RailAgents, props());
  (find("[data-test=rail-agent-steward]") as HTMLButtonElement).click();
  await set({});
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=rail-talk] [data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  find("[data-test=rail-talk] [data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.talk, [[{ agent: "steward", text: "", files: [photo] }]]);
});

const many = (n: number) => ({ id: "dev", name: "Fauré", has_face: false, session: "s0", status: "terminée", interventions: n, sessions: Array.from({ length: n }, (_, i) => sess(`s${i}`, `dev-${i + 1}`)) }) as unknown as CardAgent;

test("each agent unfolds on its sessions, the newest first, every one a link", async () => {
  const { find, findAll, set } = await mount(RailAgents, props());
  assert.equal(find("[data-test=sessions-of-steward]"), null, "folded until asked");
  (find("[data-test=sessions-toggle-steward]") as HTMLButtonElement).click();
  await set({});
  assert.deepEqual(findAll("[data-test=sessions-of-steward] li").map((li) => li.querySelector(".sess-link")!.textContent!.trim()), ["steward-1"]);
});

test("past 3 sessions the oldest are folded behind « + N plus anciennes », then « replier »", async () => {
  const { find, findAll, set } = await mount(RailAgents, props({ agents: [many(5)] }));
  (find("[data-test=sessions-toggle-dev]") as HTMLButtonElement).click();
  await set({});
  const names = () => findAll("[data-test=sessions-of-dev] li .sess-link").map((a) => a.textContent!.trim());
  assert.deepEqual(names(), ["dev-1", "dev-2", "dev-3"]);
  const older = find("[data-test=sessions-older-dev]") as HTMLButtonElement;
  assert.equal(older.textContent!.trim(), "+ 2 plus anciennes");
  older.click();
  await set({});
  assert.deepEqual(names(), ["dev-1", "dev-2", "dev-3", "dev-4", "dev-5"]);
  const fold = find("[data-test=sessions-older-dev]") as HTMLButtonElement;
  assert.equal(fold.textContent!.trim(), "replier");
  fold.click();
  await set({});
  assert.equal(names().length, 3);
});

test("the handler's row opens the exchange in the reading and chooses nobody; another row still chooses its agent", async () => {
  const { find, set, emitted } = await mount(RailAgents, props({ handler: "card-handler" }));
  (find("[data-test=rail-agent-card-handler]") as HTMLButtonElement).click();
  await set({});
  assert.deepEqual(emitted.open, [["echange"]]);
  assert.equal(find("[data-test=rail-talk]"), null);
  (find("[data-test=rail-agent-steward]") as HTMLButtonElement).click();
  await set({});
  assert.ok(find("[data-test=rail-talk]"));
  assert.equal(emitted.open.length, 1);
});
