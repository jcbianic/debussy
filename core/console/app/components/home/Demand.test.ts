import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { demandChoices, emptyDemand, type DemandForm } from "../../utils/demand.ts";
import { inLanguage, tongueOf } from "../../../test/i18n.ts";
import Demand from "./Demand.vue";
const FR_TONGUE = tongueOf("fr");

const boards = [{ id: "site", name: "Site" }, { id: "docs", name: "Docs" }];
const agents = [{ id: "ab12cd", label: "Ravel — Product Owner" }, { id: "ef34gh", label: "Satie" }];
const props = (o: { form?: Partial<DemandForm>; instance?: boolean; boards?: typeof boards; agents?: typeof agents; error?: string } = {}) => ({
  open: true, busy: false, error: o.error ?? "", boards: o.boards ?? boards, agents: o.agents ?? agents,
  choices: demandChoices({ boards: o.boards ?? boards, instance: o.instance ?? true, agents: (o.agents ?? agents).length }, FR_TONGUE),
  form: { ...emptyDemand(), kind: "board", board: "site", ...o.form } as DemandForm,
});
const pressed = (m: Awaited<ReturnType<typeof mount>>) => m.findAll("[data-test=home-demand-kind] button").filter((b) => b.getAttribute("aria-pressed") === "true").map((b) => b.textContent!.trim());

test("the three choices are offered, the form's own pressed", async () => {
  const m = await mount(Demand, props());
  assert.deepEqual(m.findAll("[data-test=home-demand-kind] button").map((b) => b.textContent!.trim()), ["Au steward d'un board", "Au steward de l'instance", "Apprentissage"]);
  assert.deepEqual(pressed(m), ["Au steward d'un board"]);
});

test("UX 2: the dialog says that work to be done is a card, made by the « + », in French and in English", async () => {
  assert.match((await mount(Demand, props())).find("[data-test=home-demand-when]")!.textContent!, /Pour du travail à faire, créez une carte \(\+\)\./);
  await inLanguage("en", async () => assert.match((await mount(Demand, props())).find("[data-test=home-demand-when]")!.textContent!, /For work to be done, create a card \(\+\)\./));
});

test("a choice that is off stays shown, disabled, its reason in its hint: the instance's when Debussy runs bare, the board's with no steward", async () => {
  const m = await mount(Demand, props({ instance: false, boards: [], form: { kind: "learn" } }));
  const [board, instance, learn] = m.findAll("[data-test=home-demand-kind] button") as HTMLButtonElement[];
  assert.deepEqual([board!.disabled, instance!.disabled, learn!.disabled], [true, true, false]);
  assert.match(instance!.title, /sans instance/);
  assert.match(board!.title, /steward/);
});

test("choosing another asks the form to change its kind", async () => {
  const forms: DemandForm[] = [];
  const m = await mount(Demand, { ...props(), "onUpdate:form": (f: DemandForm) => forms.push(f) });
  (m.findAll("[data-test=home-demand-kind] button")[1] as HTMLButtonElement).click();
  assert.equal(forms[0]!.kind, "instance");
});

test("a board's steward: the board among those with one, then the text through a composer", async () => {
  const m = await mount(Demand, props());
  const select = m.find("[data-test=home-demand-board]") as HTMLSelectElement;
  assert.deepEqual([...select.options].map((o) => o.textContent!.trim()), ["Site", "Docs"]);
  assert.ok(m.find("[data-test=home-demand-text]"), "BaseComposer");
  assert.equal(m.find("[data-test=home-demand-agent]"), null);
});

test("the instance's steward needs no other field than the text", async () => {
  const m = await mount(Demand, props({ form: { kind: "instance" } }));
  assert.equal(m.find("[data-test=home-demand-board]"), null);
  assert.equal(m.find("[data-test=home-demand-agent]"), null);
  assert.ok(m.find("[data-test=home-demand-text]"));
});

test("a learning: the agent and the assignments it reads, no text", async () => {
  const m = await mount(Demand, props({ form: { kind: "learn", agent: "ab12cd" } }));
  assert.deepEqual([...(m.find("[data-test=home-demand-agent]") as HTMLSelectElement).options].map((o) => o.textContent!.trim()), ["Choisir un agent", "Ravel — Product Owner", "Satie"]);
  assert.deepEqual(m.findAll("[data-test=home-demand-among] button").map((b) => b.textContent!.trim()), ["De sa version actuelle", "Les dernières", "Toutes"]);
  assert.equal(m.find("[data-test=home-demand-last]"), null, "a count only for « les dernières »");
  assert.equal(m.find("[data-test=home-demand-text]"), null);
  const last = await mount(Demand, props({ form: { kind: "learn", agent: "ab12cd", among: "last" } }));
  assert.ok(last.find("[data-test=home-demand-last]"));
});

test("sending waits for what the choice needs, then emits submit", async () => {
  const empty = await mount(Demand, props({ form: { text: "" } }));
  assert.equal((empty.find("button[type=submit]") as HTMLButtonElement).disabled, true);
  const full = await mount(Demand, props({ form: { text: "ajoute une colonne" } }));
  assert.equal((full.find("button[type=submit]") as HTMLButtonElement).disabled, false);
  full.find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(full.emitted.submit, [[]]);
});

test("UX 3: the lists Board and Agent are named by the label that points to them, in French and in English", async () => {
  const named = async (kind: "board" | "learn", name: string) => {
    const m = await mount(Demand, props({ form: { kind } }));
    const select = m.find(kind === "board" ? "[data-test=home-demand-board]" : "[data-test=home-demand-agent]") as HTMLSelectElement;
    assert.ok(select.id);
    assert.equal(m.find(`[data-for="${select.id}"]`)!.getAttribute("data-label"), name);
  };
  await named("board", "Board");
  await named("learn", "Agent");
  await inLanguage("en", async () => { await named("board", "Board"); await named("learn", "Agent"); });
});

test("UX 3: choosing a board or an agent asks the form to change", async () => {
  const forms: DemandForm[] = [];
  for (const [kind, id] of [["board", "docs"], ["learn", "ef34gh"]] as const) {
    const m = await mount(Demand, { ...props({ form: { kind } }), "onUpdate:form": (f: DemandForm) => forms.push(f) });
    const select = m.find("select") as HTMLSelectElement;
    select.value = id;
    select.dispatchEvent(new Event("change", { bubbles: true }));
  }
  assert.deepEqual([forms[0]!.board, forms[1]!.agent], ["docs", "ef34gh"]);
});

test("UX 3: with nothing written, « Envoyer » is an outline and the text's field says what is missing, in French and in English", async () => {
  const empty = await mount(Demand, props({ form: { text: " " } }));
  assert.deepEqual(["variant", "color"].map((a) => empty.find("button[type=submit]")!.getAttribute(a)), ["outline", "neutral"]);
  assert.equal(empty.find("[data-label=Demande]")!.getAttribute("help"), "Écrivez votre demande");
  const full = await mount(Demand, props({ form: { text: "ajoute" } }));
  assert.deepEqual(["variant", "color"].map((a) => full.find("button[type=submit]")!.getAttribute(a)), ["solid", "primary"]);
  assert.equal(full.find("[data-label=Demande]")!.getAttribute("help"), null);
  await inLanguage("en", async () => assert.equal((await mount(Demand, props({ form: { text: "" } }))).find("[data-label=Request]")!.getAttribute("help"), "Write your request"));
});

test("a refusal of the brick is shown in the dialog; with no choice on, the dialog says to start with the instance's steward", async () => {
  await mount(Demand, props({ error: "un seul apprentissage ouvert" }));
  assert.match(document.body.textContent!, /un seul apprentissage ouvert/);
  const none = await mount(Demand, props({ instance: false, boards: [], agents: [], form: { kind: "" } }));
  assert.match(none.find("[data-test=home-demand-none]")!.textContent!, /steward de l'instance/);
});
