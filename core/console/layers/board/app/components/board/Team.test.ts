import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardRecruit } from "../../utils/boardTeam.ts";
import Team from "./Team.vue";

const recruit = (agent: string, o: Partial<{ working: boolean; awaits: boolean; posts: BoardRecruit["posts"]; department: string; cards: number; reliefs: number; has_face: boolean }> = {}) =>
  ({ agent, agent_name: agent.toUpperCase(), posts: [{ function: "board-steward", post: "" }], department: "", working: false, awaits: false, has_face: false, cards: 0, reliefs: 0, ...o });
const option = (agent: string, o: { title?: string; description?: string } = {}) => ({ agent, agent_name: agent.toUpperCase(), has_face: false, title: "", description: "", ...o });

test("the team lists every agent with its posts and its state, the Steward first and crowned, whatever the order it was given", async () => {
  const recruits = [recruit("satie", { posts: [{ function: "stage-steward", post: "todo" }, { function: "stage-steward", post: "done" }] }), recruit("ravel")];
  const { find, findAll } = await mount(Team, { recruits, head: "ravel", atWork: ["satie"] });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(find("[data-test=board-team]")!.getAttribute("aria-label"), "Équipe du board");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /RAVEL\s*Board Steward\s*au repos/);
  assert.match(rows[1]!.textContent!, /SATIE\s*Garde l'état « todo », Garde l'état « done »\s*au travail/);
  assert.ok(rows[0]!.querySelector("[data-head]"));
  assert.equal(rows[1]!.querySelector("[data-head]"), null);
});

test("393:C2 a recruitable option shows the candidate's title under its name, and nothing when its file writes none", async () => {
  const options = [option("ravel", { title: "Product Owner", description: "Tient le cap." }), option("satie")];
  const { findAll } = await mount(Team, { recruits: [recruit("faure")], head: "faure", atWork: [], adding: true, options });
  const rows = findAll("[data-test=board-recruit-option]");
  assert.equal(rows[0]!.querySelector("[data-test=role]")!.textContent, "Product Owner");
  assert.equal(rows[0]!.querySelector("[data-test=role]")!.getAttribute("title"), "Tient le cap.");
  assert.equal(rows[1]!.querySelector("[data-test=role]"), null);
});

test("a line shows the agent's role under its name, its description in the tooltip, and nothing when there is none", async () => {
  const { findAll } = await mount(Team, { recruits: [recruit("ravel", { title: "Product Owner", description: "Tient le cap." } as never), recruit("satie")], head: "ravel", atWork: [] });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(rows[0]!.querySelector("[data-test=role]")!.textContent, "Product Owner");
  assert.equal(rows[0]!.querySelector("[data-test=role]")!.getAttribute("title"), "Tient le cap.");
  assert.equal(rows[1]!.querySelector("[data-test=role]"), null);
});

test("a recruit holding no post says its department", async () => {
  const { findAll } = await mount(Team, { recruits: [recruit("ravel"), recruit("farrenc", { posts: [], department: "Tech" })], head: "ravel", atWork: [] });
  assert.equal(findAll("[data-test=board-recruit]")[1]!.querySelector(".board-recruit__posts")!.textContent, "Tech");
});

test("on an unreadable board the lines carry no state", async () => {
  const { find } = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: null });
  assert.equal(find("[data-test=board-recruit-state]"), null);
  assert.equal(find("[data-test=board-recruit-talk]")!.getAttribute("aria-label"), "Parler à RAVEL");
});

test("a recruit shows its face or its initial; a conversation that waits for the Director is marked", async () => {
  const { findAll } = await mount(Team, { recruits: [recruit("ravel", { has_face: true, awaits: true }), recruit("satie")], head: "ravel", atWork: [] });
  const rows = findAll("[data-test=board-recruit]");
  assert.equal(rows[0]!.querySelector("img")!.getAttribute("src"), "/api/agents/ravel/face");
  assert.equal(rows[0]!.getAttribute("data-awaits"), "true");
  assert.equal(rows[1]!.querySelector("img"), null);
  assert.equal(rows[1]!.querySelector(".persona__initial")!.textContent, "S");
  assert.equal(rows[1]!.getAttribute("data-awaits"), null);
});

test("a line opens the conversation with its agent, and « Sa page » leads to its page", async () => {
  const { findAll, emitted } = await mount(Team, { recruits: [recruit("ravel"), recruit("lucie")], head: "ravel", atWork: [] });
  const rows = findAll("[data-test=board-recruit]");
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=board-recruit-page]")!.getAttribute("href")), ["/agents/ravel", "/agents/lucie"]);
  (rows[1]!.querySelector("[data-test=board-recruit-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["lucie"]]);
});

test("the number of cards in progress is absent at zero, a button pressed while its agent's cards are shown, and the reliefs are in its tip", async () => {
  const { findAll, emitted, set } = await mount(Team, { recruits: [recruit("farrenc", { cards: 2, reliefs: 1 }), recruit("ravel")], head: "ravel", atWork: [], agent: "" });
  const counts = findAll("[data-test=board-recruit-missions]") as HTMLButtonElement[];
  assert.equal(counts.length, 1);
  assert.equal(counts[0]!.getAttribute("aria-label"), "Voir les 2 cartes en cours de FARRENC");
  assert.equal(counts[0]!.getAttribute("title"), "2 cartes en cours, 1 relève");
  assert.equal(counts[0]!.getAttribute("aria-pressed"), "false");
  counts[0]!.click();
  assert.deepEqual(emitted.filter, [["farrenc"]]);
  await set({ agent: "farrenc" });
  assert.equal(findAll("[data-test=board-recruit-missions]")[0]!.getAttribute("aria-pressed"), "true");
});

test("« Recruter » opens the choice; one click on an agent recruits it, and none left is said", async () => {
  const closed = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: [] });
  assert.equal(closed.find("[data-test=board-recruit-pick]"), null);
  (closed.find("[data-test=board-recruit-add]") as HTMLElement).click();
  assert.deepEqual(closed.emitted.toggle, [[]]);
  const farrenc = option("farrenc");
  const open = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: [], adding: true, options: [farrenc, option("chopin")] });
  assert.equal(open.find("[data-test=board-recruit-option-id]"), null);
  (open.findAll("[data-test=board-recruit-option]")[0] as HTMLElement).click();
  assert.deepEqual(open.emitted.recruit, [[farrenc]]);
  assert.equal(open.findAll("[data-test=board-recruit-post]").length, 0);
  const none = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: [], adding: true, options: [] });
  assert.match(none.find("[data-test=board-recruit-none]")!.textContent!, /Aucun agent/);
  const waits = await mount(Team, { recruits: [recruit("ravel")], head: "ravel", atWork: [], adding: true, options: undefined });
  assert.equal(waits.find("[data-test=board-recruit-none]")!.textContent, "…", "who may be recruited is not read yet");
});

test("a refusal is shown, the recruit just added is marked, and the edit says where it was written and that the team now bounds the delegations", async () => {
  const { find, findAll } = await mount(Team, {
    recruits: [recruit("ravel"), recruit("satie")], head: "ravel", atWork: [], adding: true, options: [], failure: "déjà recruté", added: "satie", written: "boards/flux.toml", warned: true,
  });
  assert.equal(find("[data-test=board-recruit-failure]")!.textContent!.trim(), "déjà recruté");
  assert.equal(findAll("[data-test=board-recruit]")[1]!.getAttribute("data-new"), "true");
  assert.equal(find("[data-test=board-recruit-written]")!.textContent!.trim(), "Écrit dans boards/flux.toml, pas encore commité.");
  assert.equal(find("[data-test=board-recruit-bound]")!.textContent!.trim(), "L'équipe borne désormais les délégations.");
});

test("each line's ⋯ menu offers a dismissal that asks to be confirmed, and a holder's is greyed with its reason", async () => {
  const { findAll, find, emitted } = await mount(Team, { recruits: [recruit("ravel"), recruit("farrenc", { posts: [], department: "Tech" })], head: "ravel", atWork: [] });
  assert.equal(find("[data-test=board-recruit-menu]"), null);
  (findAll("[data-test=board-recruit-actions]")[1] as HTMLElement).click();
  await nextTick();
  const dismiss = find("[data-test=board-recruit-dismiss]") as HTMLButtonElement;
  assert.equal(dismiss.textContent!.trim(), "Renvoyer du board");
  dismiss.click();
  await nextTick();
  assert.deepEqual(emitted.dismiss ?? [], []);
  assert.equal(dismiss.textContent!.trim(), "Confirmer le renvoi");
  dismiss.click();
  await nextTick();
  assert.deepEqual(emitted.dismiss, [["farrenc"]]);
  assert.equal(find("[data-test=board-recruit-menu]"), null);
  (findAll("[data-test=board-recruit-actions]")[0] as HTMLElement).click();
  await nextTick();
  assert.equal((find("[data-test=board-recruit-dismiss]") as HTMLButtonElement).disabled, true);
  assert.match(find("[data-test=board-recruit-kept]")!.textContent!, /tient un poste \(Board Steward\)/);
});
