import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import QuestionHead from "./QuestionHead.vue";

const question = { id: "mobile", text: "Garder la colonne ?", context: "Elle prend **30 %**.", background: "# Le détail\n\nLe contexte large." };
const tick = () => new Promise((r) => setTimeout(r, 0));

test("the title, the description in Markdown, then the folded « Contexte élargi », in that order", async () => {
  const { find, findAll } = await mount(QuestionHead, { question });
  assert.deepEqual([...find("[data-test=card-question-head]")!.children].map((c) => c.tagName === "H3" ? "title" : c.className.split(" ")[0]), ["title", "card-question__context", "disclosure"]);
  assert.equal(find("h3")!.textContent, "Garder la colonne ?");
  assert.equal(find(".card-question__context strong")!.textContent, "30 %");
  assert.match(find("[data-test=card-context-mobile] button")!.textContent!, /Contexte élargi/);
  assert.equal(find("[data-test=card-context-mobile] button")!.getAttribute("aria-expanded"), "false");
  assert.equal(findAll(".disclosure__body").length, 0);   // folded: its Markdown is not drawn
});

test("a question with no wider context has no fold, and one with no description draws none", async () => {
  const plain = await mount(QuestionHead, { question: { ...question, background: "" } });
  assert.equal(plain.find(".disclosure"), null);
  assert.ok(plain.find(".card-question__context"));
  const bare = await mount(QuestionHead, { question: { ...question, context: "", background: "" } });
  assert.deepEqual([...bare.find("[data-test=card-question-head]")!.children].map((c) => c.tagName), ["H3"]);
});

test("a click unfolds it at once, in Markdown with its headings under the question's h3, and says so to the page", async () => {
  const { find, emitted, set } = await mount(QuestionHead, { question, open: false });
  (find("[data-test=card-context-mobile] button") as HTMLElement).click();
  await tick();
  assert.deepEqual(emitted["update:open"], [[true]]);
  await set({ open: true });
  assert.equal(find("[data-test=card-context-mobile] h4")!.textContent, "Le détail");
  assert.equal(find("[data-test=card-context-mobile] .md p")!.textContent, "Le contexte large.");
});

test("the key is named on the fold only when the page says it is bound", async () => {
  assert.equal((await mount(QuestionHead, { question, shortcut: true })).find("[data-test=card-context-mobile] button")!.getAttribute("aria-keyshortcuts"), "c");
  assert.equal((await mount(QuestionHead, { question })).find("[data-test=card-context-mobile] button")!.getAttribute("aria-keyshortcuts"), null);
});
