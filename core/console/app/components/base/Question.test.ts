import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import Question from "./Question.vue";

const line = (o = {}) => ({ id: 4, actor: "s1", actor_name: "Schubert · steward d'étape landing", at: "2026-11-26T09:00:00Z", by: "", kind: "question", label: "Question au Directeur", text: "Je fusionne la PR 980 en squash ?", answerable: [{ id: "answer", label: "Réponse", answers: "question", by: "director" }], ...o });
const props = (o = {}) => ({ line: line(), ...o });

test("the author and the text are shown, the text cut by the CSS, not by the script", async () => {
  const { find } = await mount(Question, props());
  assert.match(find("[data-test=question-who]")!.textContent!, /Schubert/);
  assert.equal(find("[data-test=question-text]")!.textContent, "Je fusionne la PR 980 en squash ?");
});

test("« Répondre » opens the composer; its send stays disabled while the text is empty", async () => {
  const { find } = await mount(Question, props());
  assert.equal(find("textarea"), null);
  (find("[data-test=question-reply]") as HTMLButtonElement).click();
  await nextTick();
  assert.ok(find("textarea"));
  assert.equal((find(".composer__send") as HTMLButtonElement).disabled, true);
});

test("Ctrl+Entrée sends: reply carries the kind, the question's line and the text", async () => {
  const { find, emitted } = await mount(Question, props());
  (find("[data-test=question-reply]") as HTMLButtonElement).click();
  await nextTick();
  const area = find("textarea") as HTMLTextAreaElement;
  area.value = "Oui.";
  area.dispatchEvent(new Event("input", { bubbles: true }));
  await nextTick();
  area.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));
  await nextTick();
  assert.deepEqual(emitted.reply, [[{ kind: "answer", to: 4, text: "Oui." }]]);
});

test("510:C3 the author's face is the agent's, never the session's", async () => {
  const { find } = await mount(Question, props({ line: line({ agent: "farrenc", has_face: true }) }));
  assert.equal(find("[data-test=question-who] img")!.getAttribute("src"), "/api/agents/farrenc/face");
});

test("510:C3 an agent with no face shows its initial", async () => {
  const { find } = await mount(Question, props({ line: line({ agent: "farrenc", has_face: false }) }));
  assert.equal(find("[data-test=question-who] img"), null);
  assert.equal(find("[data-test=question-who] .persona__initial")!.textContent, "S");
});
