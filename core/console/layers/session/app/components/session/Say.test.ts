import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Say from "./Say.vue";

const long = Array.from({ length: 12 }, (_, i) => `ligne ${i}`).join("\n\n");
const click = async (el: Element | null) => { (el as HTMLElement).click(); await nextTick(); };

test("a short say is drawn as it is, with no fold", async () => {
  const { find } = await mount(Say, { text: "je lis `a.py`", size: 12, cut: false });
  assert.equal(find("code")?.textContent, "a.py");
  assert.equal(find("[data-test=say-more]"), null);
});

test("over seven lines it is folded, with « Lire tout » and its size; one click unfolds it, « Replier » folds it back", async () => {
  const { find } = await mount(Say, { text: long, size: 3100, cut: false });
  assert.ok(find("[data-folded]"));
  assert.match(find("[data-test=say-more]")?.textContent ?? "", /Lire tout\s*3,1 k car\./);
  await click(find("[data-test=say-more]"));
  assert.equal(find("[data-folded]"), null);
  assert.match(find("[data-test=say-more]")?.textContent ?? "", /Replier/);
  await click(find("[data-test=say-more]"));
  assert.ok(find("[data-folded]"));
});

test("341:C2 unfolding a say that is cut asks for the whole; one that is whole asks nothing", async () => {
  const cut = await mount(Say, { text: long, size: 3100, cut: true });
  await click(cut.find("[data-test=say-more]"));
  assert.equal(cut.emitted.unfold!.length, 1);
  const whole = await mount(Say, { text: long, size: 3100, cut: false });
  await click(whole.find("[data-test=say-more]"));
  assert.equal(whole.emitted.unfold, undefined);
});

test("unfolded and cut, the extract ends with the mark until the whole arrives; then the whole replaces it", async () => {
  const m = await mount(Say, { text: long, size: 3100, cut: true, read: { state: "reading" } });
  await click(m.find("[data-test=say-more]"));
  assert.match(m.find(".cut")?.textContent ?? "", /coupé ici/);
  const full = long + "\n\nla fin";
  await m.set({ read: { state: "whole", step: { i: 0, say: full, tool: null } } });
  assert.equal(m.find(".cut"), null);
  assert.match(m.find(".say__text")?.textContent ?? "", /la fin/);
});

test("a Hub that does not answer offers Réessayer; a stream that is gone leaves the extract marked", async () => {
  const down = await mount(Say, { text: long, size: 3100, cut: true, read: { state: "down" } });
  await click(down.find("[data-test=say-more]"));
  await click(down.find("[data-test=retry]"));
  assert.equal(down.emitted.retry!.length, 1);
  const gone = await mount(Say, { text: long, size: 3100, cut: true, read: { state: "gone" } });
  await click(gone.find("[data-test=say-more]"));
  assert.match(gone.find("[data-test=read-gone]")?.textContent ?? "", /seul l'extrait reste/);
  assert.ok(gone.find(".cut"));
});

test("341:B2 a say cut at a few lines is folded too, with « Lire tout », and asks for the whole", async () => {
  const m = await mount(Say, { text: "un paragraphe\n\nun autre", size: 7412, cut: true });
  assert.ok(m.find("[data-folded]"));
  assert.match(m.find("[data-test=say-more]")?.textContent ?? "", /Lire tout/);
  await click(m.find("[data-test=say-more]"));
  assert.deepEqual(m.emitted.unfold, [[]]);
});

test("341:B3 a say asks again each time it is unfolded while the region has no whole for it", async () => {
  const m = await mount(Say, { text: "court", size: 7412, cut: true });
  await click(m.find("[data-test=say-more]"));
  await click(m.find("[data-test=say-more]"));
  await click(m.find("[data-test=say-more]"));
  assert.equal(m.emitted.unfold!.length, 2);
});
