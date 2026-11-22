// A card's DAG, its verdict panel, its outline and a prototype's proposal in English: the words are the catalogue's, the data (titles,
// names, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { AWAITED, DAG_NODES, DAG_TALLY, detail, QUESTIONS_DONE } from "../../../test/fixtures.ts";
import Dag from "./Dag.vue";
import DecidePanel from "./DecidePanel.vue";
import Outline from "./Outline.vue";
import PrototypeProposal from "./PrototypeProposal.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();
const props = (more = {}) => ({ nodes: DAG_NODES, tally: DAG_TALLY, deposit: { id: 40 }, type: "plan", version: { n: 3, at: "2026-11-20T09:14:00" }, label: "Le DAG", box: "", busy: false, failure: "", working: true, ...more });

test("a DAG in navigation says its head, its boxes and its levels in English", async () => {
  await inLanguage("en", async () => {
    const dag = await mount(Dag, props());
    assert.match(text(dag.find, "[data-test=card-dag-head]"), /Le DAGv3 · 09:141 done2 ready1 blocked1 to specifyThe agent is workingNext ready →/);
    assert.equal(dag.find("[data-test=card-dag-box-stockage]")!.getAttribute("aria-label"), "Stockage. Blocked. 2 questions · after: Données. Enter the box");
    assert.match(text(dag.find, "[data-test=card-dag-level-0]"), /^Level 1 · first/);
    assert.match(text(dag.find, "[data-test=card-dag-level-1]"), /^Level 2/);
  });
});

test("a box opened says its trail, its rail and its thread in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Dag, props({ box: "stockage" }));
    assert.equal(find("[data-test=card-dag-trail]")!.getAttribute("aria-label"), "Where you are in the DAG");
    assert.match(text(find, "[data-test=card-dag-trail]"), /^← DAGLevel 3 of 4 · after Données · unblocks RythmeAfterDonnées.*UnblocksRythme/);
    assert.match(text(find, "[data-test=card-dag-waits]"), /^Blocked\. Send “Données” first\./);
    assert.match(text(find, "[data-test=card-dag-side]"), /ThreadNo exchange on this box\./);
    assert.equal(text(find, "[data-test=card-dag-comment-label]"), "Comment without sending the box");
    assert.equal(text(find, "[data-test=card-dag-comment-send]"), "Send the comment");
  });
});

test("the verdict panel says its words in English", async () => {
  const framing = { ...AWAITED.deposits[0]!, id: 5, type: "framing", name: "cadrage.md" };
  const awaiting = detail({ awaited: [{ ...AWAITED, id: "framing", label: "Verdict", on: ["framing"], deposits: [framing] }] });
  const answers = QUESTIONS_DONE.versions[0]!.deposits[0]!.questions;
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(DecidePanel, { open: true, detail: awaiting, pieces: [{ deposit: framing, version: 1, aimed: true, shows: "markdown" }], texts: { 5: "# Le cadrage" }, answers, left: 2, busy: false, failure: "" });
    assert.equal(find("[data-description]")!.textContent, "Self · card 1");
    assert.equal(text(find, "[data-test=card-decide-page]"), "Its page");
    assert.deepEqual(findAll("[data-test=card-decide-tabs] button").map((b) => b.textContent!.trim()), ["cadrage.md Subject of the verdict", "Answers"]);
    assert.equal(text(find, "[data-test=card-decide-aimed]"), "Subject of the verdict");
    assert.equal(text(find, "[data-test=card-decide-next]"), "Next card (2 more to decide)");
    const none = await mount(DecidePanel, { open: true, detail: detail({ awaited: [] }), pieces: [], texts: {}, answers: [], left: 0, busy: false, failure: "" });
    assert.equal(text(none.find, "[data-test=card-decide-nothing]"), "Nothing to decide on this card.");
    assert.equal(text((await mount(DecidePanel, { open: true, detail: null, pieces: [], texts: {}, answers: [], left: 0, busy: false, failure: "" })).find, "[data-test=card-decide-reading]"), "Reading the card…");
  });
});

test("a prototype's proposal and a document's outline say their words in English", async () => {
  await inLanguage("en", async () => {
    const proposal = await mount(PrototypeProposal, { text: "Write it?" });
    assert.equal(text(proposal.find, "[data-test=card-prototype-send]"), "Send");
    assert.equal(text(proposal.find, "[data-test=card-prototype-ignore]"), "Ignore");
    assert.equal((await mount(Outline, { entries: [{ id: "a", text: "A", under: [] }] })).find("[data-test=outline]")!.getAttribute("aria-label"), "Contents");
  });
});
