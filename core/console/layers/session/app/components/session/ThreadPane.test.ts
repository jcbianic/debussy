import { test } from "node:test";
import { h, ref } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ThreadPane from "./ThreadPane.vue";

const persona = { id: "air", name: "Air", has_face: false };
const base = { title: "Découper les PR", session: "s1", chat: null, error: false, now: 0, persona };

test("the pane names the thread, leads to its session's page, and has no composer: it is read, not written", async () => {
  const { find } = await mount(ThreadPane, base);
  assert.equal(find("[data-test=thread-title]")!.textContent, "Découper les PR");
  assert.equal(find("[data-test=thread-page]")!.getAttribute("href"), "/observability/sessions/s1");
  assert.equal(find("[data-test=talk]"), null);
  assert.equal(find("form"), null);
});

test("while the conversation is read it says so; a read that failed says so too and is never an empty chat", async () => {
  const reading = await mount(ThreadPane, base);
  assert.ok(reading.find("[data-test=thread-reading]"));
  const failed = await mount(ThreadPane, { ...base, error: true });
  assert.ok(failed.find("[data-test=thread-failed]"));
  assert.equal(failed.find("[data-test=thread-reading]"), null);
});

test("the cross hides the panel, and says so", async () => {
  const { find, emitted } = await mount(ThreadPane, base);
  (find("[data-test=thread-hide]") as HTMLElement).click();
  assert.deepEqual(emitted.hide, [[]]);
  assert.equal(find("[data-test=thread-hide]")!.getAttribute("aria-label"), "Fermer le panneau");
});

test("an actions row the layout gives is drawn under the head, before the conversation is read; none is drawn without it", async () => {
  const withRow = await mount(ThreadPane, base, { actions: () => "GESTES" });
  assert.match(withRow.find("[data-test=thread-actions]")!.textContent!, /GESTES/);
  assert.equal(withRow.find("[data-test=thread-reading]")!.textContent!.length > 0, true);
  const without = await mount(ThreadPane, base);
  assert.equal(without.find("[data-test=thread-actions]"), null);
});

test("a footer the layout gives is drawn under the conversation once it is read, and not before", async () => {
  (globalThis as Record<string, unknown>).useStickyScroll = () => ({ atBottom: ref(true), measure() {}, toBottom() {}, follow() {}, leave() {} });   // this layer's scroll helper, stood in for (its own tests are its)
  const chat = { runs: [], queue: [], last: null, persona: null } as never;
  const withChat = await mount(ThreadPane, { ...base, chat }, { footer: () => "RÉPONSE" });
  assert.match(withChat.find(".chat__footer")!.textContent!, /RÉPONSE/);
  const reading = await mount(ThreadPane, base, { footer: () => "RÉPONSE" });
  assert.doesNotMatch(reading.find(".talk__body")!.textContent!, /RÉPONSE/);
});

test("a nav the layout gives is drawn in the head, before the cross; none is drawn without it", async () => {
  const withNav = await mount(ThreadPane, base, { nav: () => h("i", { "data-test": "nav" }, "PILE") });
  const kids = [...withNav.find(".thread-head")!.children].map((k) => k.getAttribute("data-test"));
  assert.ok(kids.includes("nav") && kids.indexOf("nav") < kids.indexOf("thread-hide"), "before the cross");
  const without = await mount(ThreadPane, base);
  assert.equal(without.find("[data-test=nav]"), null);
});

test("a default content replaces the reading and the conversation, and no link leads to a session when there is none", async () => {
  const { find } = await mount(ThreadPane, { ...base, session: "" }, { default: () => h("p", { "data-test": "end" }, "Fin") });
  assert.ok(find("[data-test=end]"));
  assert.equal(find("[data-test=thread-reading]"), null);
  assert.equal(find("[data-test=thread-failed]"), null);
  assert.equal(find("[data-test=thread-page]"), null);
});
