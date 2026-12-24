import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import Archive from "./Archive.vue";

const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;
const tick = () => new Promise((r) => setTimeout(r));

async function open(busy = false) {
  const m = await mount(Archive, { busy });
  const press = async (name: string) => { button(m.find, name)!.click(); await tick(); };
  await press("archive");
  const why = () => m.find("[data-test=archive-reason]") as HTMLInputElement;
  const type = async (text: string) => { why().value = text; why().dispatchEvent(new Event("input")); await tick(); };
  const submit = async () => { m.find("form")!.dispatchEvent(new Event("submit", { cancelable: true })); await tick(); };
  const escape = async (from: Element, more: KeyboardEventInit = {}) => {
    const e = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true, ...more });
    let reached = false;
    const hear = () => { reached = true; };
    document.addEventListener("keydown", hear);
    from.dispatchEvent(e);
    document.removeEventListener("keydown", hear);
    await tick();
    return { prevented: e.defaultPrevented, reached };
  };
  return { ...m, press, why, type, submit, escape };
}

test("667:C1 « Archiver » opens the reason field, ready to type, with its two buttons", async () => {
  const { find, why } = await open();
  assert.equal(button(find, "archive"), null);
  assert.equal(why().getAttribute("placeholder"), "Pourquoi ? (facultatif)");
  assert.equal(why().getAttribute("aria-label"), "Raison de l'archivage");
  assert.equal(why().getAttribute("enterkeyhint"), "done");
  assert.ok(button(find, "archive-confirm"));
  assert.ok(button(find, "archive-cancel"));
  assert.equal(document.activeElement, why());
});

test("667:C5 submitting the form archives with the reason as typed, once while busy", async () => {
  const { find, set, emitted, type, submit } = await open();
  assert.equal(button(find, "archive-confirm")!.getAttribute("type"), "submit");
  await type(" en double ");
  await submit();
  await set({ busy: true });
  await submit();
  assert.deepEqual(emitted.archive, [[" en double "]]);
});

test("667:C6 cancelling or Escape archives nothing, gives the focus back to « Archiver » and forgets the reason", async () => {
  const { find, press, why, type, escape, emitted } = await open();
  const closed = () => {
    assert.equal(button(find, "archive-confirm"), null);
    assert.equal(document.activeElement, button(find, "archive"));
  };
  await type("abandonnée");
  await press("archive-cancel");
  closed();
  await press("archive");
  assert.equal(why().value, "");
  assert.deepEqual(await escape(why()), { prevented: true, reached: false });
  closed();
  await press("archive");
  assert.deepEqual(await escape(button(find, "archive-cancel")!), { prevented: true, reached: false });
  closed();
  assert.deepEqual(await escape(button(find, "archive")!), { prevented: false, reached: true }, "closed, the key goes on: it still shuts the panel");
  assert.deepEqual(emitted.archive ?? [], []);
});

test("667:C6 an Escape that ends a character composition cancels nothing", async () => {
  const { find, why, escape } = await open();
  assert.deepEqual(await escape(why(), { isComposing: true }), { prevented: true, reached: false });
  assert.ok(button(find, "archive-confirm"));
});

test("667:C7 a refused archiving keeps the reason and gives the focus back to the field; nothing is cancelled while it is sent", async () => {
  const { find, set, emitted, press, why, type, submit, escape } = await open();
  await type("en double");
  await submit();
  button(find, "archive-confirm")!.focus();
  await set({ busy: true });
  assert.equal(why().readOnly, true);
  assert.equal(button(find, "archive-confirm")!.disabled, true);
  assert.equal(button(find, "archive-cancel")!.disabled, true);
  assert.deepEqual(await escape(why()), { prevented: true, reached: false });
  await set({ busy: false });
  await tick();
  assert.equal(why().value, "en double");
  assert.equal(document.activeElement, why());
  await submit();
  assert.deepEqual(emitted.archive, [["en double"], ["en double"]]);
  await press("archive-cancel");
});

test("667:C7 another act of the card going busy does not take the focus", async () => {
  const { find, set } = await open();
  button(find, "archive-cancel")!.focus();
  await set({ busy: true });
  await set({ busy: false });
  await tick();
  assert.equal(document.activeElement, button(find, "archive-cancel"));
});

test("667:C9 the field is in English on an English console", async () => {
  await inLanguage("en", async () => {
    const { why } = await open();
    assert.equal(why().getAttribute("placeholder"), "Why? (optional)");
    assert.equal(why().getAttribute("aria-label"), "Reason for archiving");
  });
});
