import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Composer from "./Composer.vue";
import { MENTIONS, type MentionSource } from "../../utils/mentions.ts";

const photo = new File(["x"], "photo.png", { type: "image/png" });
const props = (files?: File[]) => ({ modelValue: "", files });

test("a file waits as a chip, removable, and files alone may be sent", async () => {
  const { find, findAll, emitted } = await mount(Composer, props([photo]));
  assert.match(findAll("[data-test=chip]")[0]?.textContent ?? "", /photo\.png/);
  assert.equal(find("button[type=submit]")?.hasAttribute("disabled"), false, "files alone make a message");
  (find("[data-test=chip-remove]") as HTMLElement).click();
  assert.deepEqual(emitted["update:files"]?.[0], [[]]);
});

test("without text nor file the message cannot be sent", async () => {
  const { find } = await mount(Composer, props([]));
  assert.equal(find("button[type=submit]")?.hasAttribute("disabled"), true);
});

test("a dropped file joins the waiting ones", async () => {
  const { find, emitted } = await mount(Composer, props([]));
  const drop = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(drop, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=composer]")?.dispatchEvent(drop);
  assert.deepEqual(emitted["update:files"]?.[0], [[photo]]);
});

test("not bound to files, it offers none", async () => {
  const { find } = await mount(Composer, props());
  assert.equal(find("[data-test=attach]"), null);
  assert.equal(find("button[type=submit]")?.hasAttribute("disabled"), true);
});

test("a file above the composer is signalled, and no longer once it leaves", async () => {
  const { find } = await mount(Composer, props([]));
  const form = find("[data-test=composer]")!;
  form.dispatchEvent(new Event("dragover", { bubbles: true, cancelable: true }));
  await new Promise((r) => setTimeout(r));
  assert.equal(form.hasAttribute("data-drop"), true);
  form.dispatchEvent(new Event("dragleave", { bubbles: true }));
  await new Promise((r) => setTimeout(r));
  assert.equal(form.hasAttribute("data-drop"), false);
});

// Keys: one behaviour, in the composer, for every form and conversation that uses it.
const hint = "Entrée envoie · Maj+Entrée : nouvelle ligne";
const win = window as unknown as Record<string, unknown>;
const original = win.matchMedia;
afterEach(() => { win.matchMedia = original; });   // one process runs every file: the stub leaves nothing behind
const pointer = (fine: boolean) => { (window as unknown as Record<string, unknown>).matchMedia = (q: string) => ({ matches: q === "(pointer: fine)" && fine }); };
const press = (el: Element, init: KeyboardEventInit & { keyCode?: number }) => {
  const e = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true, ...init });
  if (init.keyCode) Object.defineProperty(e, "keyCode", { value: init.keyCode });
  el.dispatchEvent(e);
  return e;
};
const typed = async (more: Record<string, unknown> = {}, fine = true) => {
  pointer(fine);
  const m = await mount(Composer, { modelValue: "bonjour", ...more });
  return { ...m, area: m.find("textarea")! };
};

test("Enter sends once and does not break the line; Shift+Enter breaks it and sends nothing", async () => {
  const { area, emitted } = await typed();
  assert.equal(press(area, {}).defaultPrevented, true);
  assert.equal(emitted.submit?.length, 1);
  assert.equal(press(area, { shiftKey: true }).defaultPrevented, false);
  assert.equal(emitted.submit?.length, 1);
});

test("Ctrl+Enter and Cmd+Enter send, even on a touch screen", async () => {
  const { area, emitted } = await typed({}, false);
  press(area, { ctrlKey: true });
  press(area, { metaKey: true });
  assert.equal((emitted.submit as unknown[]).length, 2);
});

test("a touch screen keeps Enter for the line break", async () => {
  const { area, emitted, find } = await typed({}, false);
  assert.equal(press(area, {}).defaultPrevented, false);
  assert.equal(emitted.submit, undefined);
  assert.equal(find("[data-test=composer-hint]"), null);
  assert.equal(area.getAttribute("aria-keyshortcuts"), "Control+Enter Meta+Enter");
});

test("with a precise pointer, the hint says the keys and the area announces them", async () => {
  const { area, find } = await typed();
  assert.equal(find("[data-test=composer-hint]")?.textContent, hint);
  assert.equal(area.getAttribute("aria-keyshortcuts"), "Enter Control+Enter Meta+Enter");
});

test("Enter while an input method composes a word sends nothing", async () => {
  const { area, emitted } = await typed();
  assert.equal(press(area, { isComposing: true }).defaultPrevented, false);
  assert.equal(press(area, { keyCode: 229 }).defaultPrevented, false);
  assert.equal(emitted.submit, undefined);
});

test("Enter sends nothing while empty or busy, and adds no line", async () => {
  for (const more of [{ modelValue: "  " }, { busy: true }]) {
    const { area, emitted } = await typed(more);
    assert.equal(press(area, {}).defaultPrevented, true);
    assert.equal(emitted.submit, undefined);
  }
});

test("optional, Enter sends an empty text; files alone send too", async () => {
  const empty = await typed({ modelValue: "", optional: true });
  press(empty.area, {});
  assert.equal(empty.emitted.submit?.length, 1);
  const files = await typed({ modelValue: "", files: [photo] });
  press(files.area, {});
  assert.equal(files.emitted.submit?.length, 1);
});

test("the area starts at one line (its growth to five is the e2e's: jsdom measures no line)", async () => {
  const { area } = await typed();
  assert.equal(area.getAttribute("rows"), "1");
});

test("both buttons are icons named by the label, the paperclip by its own", async () => {
  const { find } = await typed({ files: [], label: "Dire au Steward" });
  const send = find("button[type=submit]")!;
  assert.equal(send.getAttribute("aria-label"), "Dire au Steward");
  assert.equal(send.getAttribute("title"), "Dire au Steward");
  assert.equal(send.textContent?.trim(), "");
  const attach = find("[data-test=attach]")!;
  assert.equal(attach.getAttribute("aria-label"), "Joindre un fichier");
  assert.equal(attach.getAttribute("title"), "Joindre un fichier");
});

test("the row runs paperclip, area, send; chips and mentions are inside the card, the error above it", async () => {
  const { find } = await typed({ files: [photo], failure: "Envoi impossible" });
  const row = [...find(".composer__row")!.children].map((n) => n.tagName === "INPUT" ? "input" : n.querySelector("textarea") || n.tagName === "TEXTAREA" ? "area" : n.getAttribute("data-test") === "attach" ? "attach" : "send");
  assert.deepEqual(row.filter((n) => n !== "input"), ["attach", "area", "send"]);
  const card = find(".composer__card")!;
  assert.ok(card.querySelector("[data-test=chip]"), "the chips are in the card");
  assert.equal(card.querySelector("[role=alert], [data-test=notice]"), null, "the error is not in the card");
  assert.match(find("form")!.textContent ?? "", /Envoi impossible/);
  assert.ok(find("form")!.firstElementChild!.textContent!.includes("Envoi impossible"), "the error comes first");
});

test("a browser with no matchMedia is taken for a precise pointer: Enter sends", async () => {
  win.matchMedia = undefined;
  const { find, emitted } = await mount(Composer, { modelValue: "bonjour" });
  press(find("textarea")!, {});
  assert.equal(emitted.submit?.length, 1);
});

test("the hint describes the area, and a key held down sends once", async () => {
  const { area, find, emitted } = await typed();
  const id = find("[data-test=composer-hint]")?.id;
  assert.ok(id);
  assert.equal(area.getAttribute("aria-describedby"), id);
  assert.equal(press(area, { repeat: true }).defaultPrevented, true);
  assert.equal(emitted.submit, undefined);
});

// Mentions: `@` and `#` open the shell's suggestions; choosing writes the id, not the sign.
const flush = () => new Promise((r) => setTimeout(r));
const source: MentionSource = async (trigger, query) =>
  trigger === "@" ? [{ id: "card-5", label: "Recrues · card-5", insert: "card-5" }, { id: "hr", label: "hr", insert: "hr" }].filter((m) => m.id.includes(query))
    : [{ id: "7", label: "Surface · carte 7", insert: "carte 7" }];
const typing = async (value: string, provided: MentionSource | null = source) => {
  const m = await mount(Composer, { modelValue: value }, undefined, provided ? [[MENTIONS, provided]] : []);
  const area = m.find("textarea") as HTMLTextAreaElement;
  area.value = value; area.setSelectionRange(value.length, value.length);
  area.dispatchEvent(new Event("input", { bubbles: true }));
  await flush();
  return { ...m, area };
};

test("an @ lists the agents as « Name · id », filtered by what follows", async () => {
  const { findAll } = await typing("dis à @ca");
  assert.deepEqual(findAll("[data-test=mention]").map((n) => n.textContent), ["Recrues · card-5"]);
});

test("choosing a suggestion writes the id in place of the sign, without the sign", async () => {
  const { find, emitted } = await typing("dis à @ca");
  find("[data-test=mention]")!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
  await flush();
  assert.deepEqual(emitted["update:modelValue"]?.[0], ["dis à card-5 "]);
  assert.equal(find("[data-test=mentions]"), null);
});

test("a # offers cards, and gives « carte n »", async () => {
  const { find, emitted } = await typing("vois #");
  assert.match(find("[data-test=mention]")?.textContent ?? "", /Surface · carte 7/);
  (find("textarea") as HTMLElement).dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", bubbles: true, cancelable: true }));
  await flush();
  assert.deepEqual(emitted["update:modelValue"]?.[0], ["vois carte 7 "]);
});

test("arrows move in the list, Enter chooses instead of sending, Escape closes", async () => {
  const { find, emitted, area } = await typing("@");
  const key = (k: string) => area.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));
  key("ArrowDown"); await flush();
  assert.equal((find("[data-active]") as HTMLElement).textContent, "hr");
  key("Enter"); await flush();
  assert.deepEqual(emitted["update:modelValue"]?.[0], ["hr "]);
  assert.equal(emitted.submit, undefined, "Enter chose, it did not send");
  const again = await typing("@");
  again.area.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  await flush();
  assert.equal(again.find("[data-test=mentions]"), null);
});

test("no source, or a sign inside a word, suggests nothing", async () => {
  assert.equal((await typing("@re", null)).find("[data-test=mentions]"), null);
  assert.equal((await typing("jc@re")).find("[data-test=mentions]"), null);
});

// Form mode: the same field in a form (a brief, a verdict's note, a review comment): no send button, the form validates.
const formHint = "⌘/Ctrl+Entrée valide · Entrée : nouvelle ligne";
const form = (more: Record<string, unknown> = {}, fine = true) => typed({ mode: "form", ...more }, fine);

test("in form mode the root is a div (no form inside a form) and there is no send button", async () => {
  const { find } = await form();
  assert.equal(find("[data-test=composer]")?.tagName, "DIV");
  assert.equal(find("button[type=submit]"), null);
  assert.equal(find("[data-test=composer]")?.getAttribute("data-mode"), "form");
});

test("in form mode Enter breaks the line and sends nothing; Ctrl+Enter and Cmd+Enter validate", async () => {
  const { area, emitted } = await form();
  assert.equal(press(area, {}).defaultPrevented, false);
  assert.equal(emitted.submit, undefined);
  assert.equal(press(area, { ctrlKey: true }).defaultPrevented, true);
  press(area, { metaKey: true });
  assert.equal(Object.values(emitted.submit ?? {}).length, 2);
});

test("in form mode a touch screen validates by the chord alone, and a busy or held key validates nothing", async () => {
  const touch = await form({}, false);
  assert.equal(press(touch.area, {}).defaultPrevented, false);
  press(touch.area, { ctrlKey: true });
  assert.equal(touch.emitted.submit?.length, 1);
  const busy = await form({ busy: true });
  press(busy.area, { ctrlKey: true });
  press((await form()).area, { ctrlKey: true, repeat: true });
  assert.equal(busy.emitted.submit, undefined);
});

test("in form mode the hint says the chord, and the form's own validation decides on an empty text", async () => {
  const { find, area, emitted } = await form({ modelValue: "" });
  assert.equal(find("[data-test=composer-hint]")?.textContent, formHint);
  assert.equal(area.getAttribute("aria-keyshortcuts"), "Control+Enter Meta+Enter");
  press(area, { ctrlKey: true });
  assert.equal(emitted.submit?.length, 1);
});

test("in form mode files and mentions work as in a conversation", async () => {
  const { find, findAll } = await form({ files: [photo] });
  assert.match(findAll("[data-test=chip]")[0]?.textContent ?? "", /photo\.png/);
  assert.ok(find("[data-test=attach]"));
  const m = await mount(Composer, { modelValue: "à @ca", mode: "form" }, undefined, [[MENTIONS, source]]);
  const area = m.find("textarea") as HTMLTextAreaElement;
  area.value = "à @ca"; area.setSelectionRange(5, 5);
  area.dispatchEvent(new Event("input", { bubbles: true }));
  await flush();
  assert.equal(m.findAll("[data-test=mention]").length, 1);
});
