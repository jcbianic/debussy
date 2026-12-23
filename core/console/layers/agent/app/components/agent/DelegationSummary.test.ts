import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../../../test/i18n.ts";
import { mount } from "../../../../../test/mount.ts";
import type { AgentDelegations } from "../../utils/agentDelegations.ts";
import DelegationSummary from "./DelegationSummary.vue";

const summary = (partners: AgentDelegations["partners"], given = 0, received = 0) => ({ given, received, partners }) as AgentDelegations;
const some = summary(
  [{ agent: "f1", agent_name: "Farrenc", title: "Compositrice", description: "", has_face: false, given: 14, received: 3 }, { agent: "c2", agent_name: "Chopin", title: "", description: "", has_face: false, given: 11, received: 0 }, { agent: "s3", agent_name: "Satie", title: "", description: "", has_face: false, given: 0, received: 2 }],
  25, 5,
);
const faced = summary([{ agent: "f1", agent_name: "Farrenc", title: "", description: "", has_face: true, given: 2, received: 0 }, { agent: "c2", agent_name: "Chopin", title: "", description: "", has_face: false, given: 1, received: 0 }], 3, 0);
const many = summary(Array.from({ length: 12 }, (_, i) => ({ agent: `a${i}`, agent_name: `Agent ${i}`, title: "", description: "", has_face: false, given: 12 - i, received: 1 })), 78, 12);

test("the head says the delegations given, received and the number of agents", async () => {
  const { find } = await mount(DelegationSummary, { summary: some });
  assert.match(find("[data-test=summary-tally]")!.textContent!.replace(/\s+/g, " "), /↗ Confiées 25.↙ Reçues 5.3 agents/);
});

test("393:C6 a partner shows its title beside its name, and none when it has none (393:C8)", async () => {
  const { findAll } = await mount(DelegationSummary, { summary: some });
  const lines = findAll("[data-test=delegation-partner]");
  assert.equal(lines[0]!.querySelector("[data-test=role]")!.textContent, "Compositrice");
  assert.equal(lines[1]!.querySelector("[data-test=role]"), null);
});

test("a partner is one line with its two bars; a way with none cannot be picked", async () => {
  const { findAll } = await mount(DelegationSummary, { summary: some });
  const lines = findAll("[data-test=delegation-partner]");
  assert.equal(lines.length, 3);
  const farrenc = lines[0]!;
  assert.match(farrenc.textContent!, /14[\s\S]*Farrenc[\s\S]*3/);
  assert.equal(farrenc.querySelectorAll("button").length, 3);
  assert.equal((lines[1]!.querySelector("[data-test=bar-received]") as HTMLButtonElement).disabled, true);
  assert.equal((lines[2]!.querySelector("[data-test=bar-given]") as HTMLButtonElement).disabled, true);
  assert.match(farrenc.querySelector("[data-test=bar-given]")!.getAttribute("aria-label")!, /14 délégations confiées à Farrenc/);
});

test("a click on the line picks the partner, on a bar the partner and its way; the picked one is pressed", async () => {
  const { find, emitted } = await mount(DelegationSummary, { summary: some, partner: "f1", side: "given" });
  (find("[data-test=partner-line]") as HTMLButtonElement).click();
  (find("[data-test=bar-given]") as HTMLButtonElement).click();
  (find("[data-test=bar-received]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.pick, [["f1", null], ["f1", "given"], ["f1", "received"]]);
  assert.equal(find("[data-test=bar-given]")!.getAttribute("aria-pressed"), "true");
  assert.equal(find("[data-test=bar-received]")!.getAttribute("aria-pressed"), "false");
  assert.equal(find("[data-test=partner-line]")!.getAttribute("aria-pressed"), "false");
});

test("past 8 partners 7 are shown and « + N autres » unfolds them; a picked hidden one unfolds by itself", async () => {
  const { find, findAll } = await mount(DelegationSummary, { summary: many });
  assert.equal(findAll("[data-test=delegation-partner]").length, 7);
  assert.match(find("[data-test=summary-fold]")!.textContent!, /\+ 5 autres/);
  (find("[data-test=summary-fold]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal(findAll("[data-test=delegation-partner]").length, 12);
  const picked = await mount(DelegationSummary, { summary: many, partner: "a10" });
  assert.equal(picked.findAll("[data-test=delegation-partner]").length, 12);
});

test("while it is read, still skeleton bars; unreadable, its own notice", async () => {
  const loading = await mount(DelegationSummary, { summary: null });
  assert.ok(loading.find("[data-test=delegations-summary-skeleton]"));
  assert.equal(loading.findAll("[data-test=delegation-partner]").length, 0);
  const bad = await mount(DelegationSummary, { summary: null, error: true });
  assert.match(bad.find("[data-test=delegations-summary-unreadable]")!.textContent!, /classement par partenaire/);
  assert.equal(bad.find("[data-test=delegations-summary-skeleton]"), null);
});

test("510:C4 a partner that has a face shows it, another shows its initial", async () => {
  const { findAll } = await mount(DelegationSummary, { summary: faced });
  const [farrenc, chopin] = findAll("[data-test=delegation-partner]");
  assert.equal(farrenc!.querySelector("img")!.getAttribute("src"), "/api/agents/f1/face");
  assert.equal(chopin!.querySelector("img"), null);
  assert.equal(chopin!.querySelector(".persona__initial")!.textContent, "C");
});

test("the head agrees its number of agents, in French and in English, and calls « confiées » what the agent gave", async () => {
  const one = summary([{ agent: "f1", agent_name: "Farrenc", title: "", description: "", has_face: false, given: 0, received: 59 }], 0, 59);
  const head = async () => { const { find } = await mount(DelegationSummary, { summary: one }); const h = find("[data-test=summary-tally]")!; return [h.textContent!.replace(/\s+/g, " ").trim(), h.getAttribute("aria-label"), find(".agent-dcols")!.textContent!]; };
  const [said, label, cols] = await head();
  assert.match(said!, /Confiées 0.*Reçues 59.*[^\d]1 agent$/);
  assert.equal(label, "0 confiées, 59 reçues, 1 agent");
  assert.match(cols!, /↗ confiées/);
  await inLanguage("en", async () => {
    const [en, enLabel] = await head();
    assert.match(en!, /Given 0.*Received 59.*[^\d]1 agent$/);
    assert.equal(enLabel, "0 given, 59 received, 1 agent");
  });
});
