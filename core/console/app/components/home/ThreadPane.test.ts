import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, markRaw } from "vue";
import { mount } from "../../../test/mount.ts";
import type { HomeThread } from "../../utils/home.ts";
import ThreadPane from "./ThreadPane.vue";

const Region = markRaw(defineComponent({ props: ["session", "moved"], setup: (p, { slots }) => () => h("div", { "data-test": "region", "data-session": p.session }, [slots.field?.()]) }));
const thread = (o: Partial<HomeThread> = {}): HomeThread => ({ key: "a1", type: "conversation", state: "director", agent: "Ravel", title: "Découper les PR", place: "", since: "", minutes: 125, session: "s1", door: { kind: "talk", agent: "ag1", board: "", name: "n", about: "" }, ...o });
const place = { at: 2, of: 3, prev: "p", next: "n" };
const show = (o: Partial<HomeThread> = {}, more: Record<string, unknown> = {}) => mount(ThreadPane, { thread: thread(o), place, region: Region, ...more });
const click = (el: Element | null) => (el as HTMLElement).dispatchEvent(new MouseEvent("click", { bubbles: true }));

test("the pane says the title, the place in the list, and reads the conversation's session in the region", async () => {
  const { find } = await show();
  assert.equal(find("[data-test=thread-title]")!.textContent, "Découper les PR");
  assert.match(find("[data-test=pile-at]")!.textContent!, /2\s*\/\s*3/);
  assert.equal(find("[data-test=region]")!.getAttribute("data-session"), "s1");
});

test("631:C9 the two closings are written out at rest, and the state takes their place otherwise", async () => {
  const rest = await show();
  click(rest.find("[data-act=close-done]"));
  assert.deepEqual(rest.emitted.close, [["done"]]);
  assert.match(rest.find("[data-act=close-dropped]")!.textContent!, /Abandonner/);
  assert.equal(rest.find("[data-act=close-done]")!.getAttribute("aria-label"), "Terminer « Découper les PR »");   // 631:C16 each closing button names its conversation
  assert.equal(rest.find("[data-act=close-dropped]")!.getAttribute("aria-label"), "Abandonner « Découper les PR »");
  for (const [o, said] of [[{ state: "agent" }, /Ravel travaille/], [{ state: "queued" }, /En file/], [{ state: "failed", working: true }, /Délégation au travail/], [{ state: "closed", outcome: "dropped" }, /abandonné/]] as const) {
    const { find } = await show(o);
    assert.equal(find("[data-act=close-done]"), null);
    assert.match(find("[data-test=read-state]")!.textContent!, said);
  }
});

test("631:C10 a refused closing is said at the head, 631:C12 a refused send above the field with the text kept", async () => {
  const closing = await show({}, { failed: { key: "a1", act: "close", why: "arrête son run" } });
  assert.match(closing.find("[data-test=read-refused]")!.textContent!, /arrête son run/);
  const sending = await show({}, { failed: { key: "a1", act: "send", why: "mise en pause" }, draft: "Oui" });
  assert.match(sending.find("form[data-test=composer]")!.textContent!, /mise en pause/);
  assert.equal((sending.find("textarea") as HTMLTextAreaElement).value, "Oui");
  assert.equal(sending.find("[data-test=read-refused]"), null);
});

test("631:C14 a closed conversation keeps its field, which sends the text written", async () => {
  const { find, emitted } = await show({ state: "closed", outcome: "done" }, { draft: "Encore un mot " });
  find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.send, [["Encore un mot"]]);
});

test("631:C14 with no way to reply the field slot still draws an element, never the region's own field", async () => {
  const { find } = await show({ type: "instance", session: "", door: { kind: "instance", agent: "", board: "", name: "n", about: "" } });
  assert.ok(find("[data-test=region] [data-test=read-field]"));
  assert.equal(find("textarea"), null);
});

test("631:C7 the one just closed is said, to be read again", async () => {
  const { find, emitted } = await show({}, { last: { key: "a0", title: "Le précédent", outcome: "done" } });
  assert.match(find("[data-test=read-last]")!.textContent!, /Le précédent · fait/);
  click(find("[data-test=read-last] button"));
  assert.deepEqual(emitted.review, [["a0"]]);
});

test("the close button and the steps are told to the page", async () => {
  const { find, emitted } = await show();
  click(find("[data-test=thread-hide]"));
  click(find("[data-act=pile-next]"));
  assert.equal(emitted.hide!.length, 1);
  assert.deepEqual(emitted.step, [[1]]);
});

test("631:C4 the pane is as high as the window lets it be from where it docks, so that the field shows without a scroll", async () => {
  const { find } = await show();
  assert.equal((find(".read") as HTMLElement).style.getPropertyValue("--sk-read-h"), `${Math.max(360, window.innerHeight - 136)}px`);
});

test("631:C15 the head has « ← » back to the list and the agent's face, its initial", async () => {
  const { find, emitted } = await show();
  click(find("[data-test=read-back]"));
  assert.equal(emitted.hide!.length, 1);
  assert.equal(find("[data-test=read-back]")!.getAttribute("aria-label"), "Retour à la liste");
  assert.equal(find(".read__head .persona__initial")!.textContent, "R");
  assert.equal((await show({ agent: "" })).find(".persona__initial"), null);
});

test("UX 7: a direct session is read as the Director's own, its age labelled, named by its title where an agent would be; it is closed on its own page", async () => {
  const { find } = await show({ direct: true, agent: "", title: "meili-typesense", state: "agent" });
  assert.match(find(".read__meta")!.textContent!, /votre session directe\s*depuis 2 h 05/);
  assert.match(find("[data-test=read-state]")!.textContent!, /meili-typesense travaille/);
  assert.match(find("textarea")!.getAttribute("placeholder")!, /meili-typesense/);
  const failed = await show({ direct: true, agent: "", state: "failed" });
  assert.equal(failed.find("[data-act=close-done]"), null);
  assert.match(failed.find("[data-test=read-state]")!.textContent!, /Échoué/);
});
