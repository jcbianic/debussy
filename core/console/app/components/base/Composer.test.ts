import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Composer from "./Composer.vue";
import { reactive, createApp, createSSRApp, h, nextTick } from "vue";
import { renderToString } from "vue/server-renderer";
import { i18n } from "../../../test/i18n.ts";
import { onConsoleEvent, type ConsoleEvent } from "../../composables/useConsoleEvents.ts";
import { MENTIONS, mentionsPlace, type MentionSource } from "../../utils/mentions.ts";
import { REWORD, type RewordAsk, type RewordService, type Reworded } from "../../utils/reword.ts";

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

const hint = "Entrée envoie · Maj+Entrée : nouvelle ligne";
const win = window as unknown as Record<string, unknown>;
const original = win.matchMedia;
afterEach(() => { win.matchMedia = original; while (told.length) told.pop()!(); });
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

test("the server draws the hint: with a precise pointer nothing is added under the field once the page lives, a touch screen lets it go", async () => {
  const page = () => createSSRApp({ render: () => h(Composer, { modelValue: "bonjour", surface: "reply" }) }).use(i18n);
  const foot = (el: Element) => el.querySelector(".composer__foot")?.textContent ?? null;
  for (const [fine, then] of [[true, hint], [false, null]] as const) {
    pointer(fine);
    const el = document.createElement("div");
    el.innerHTML = await renderToString(page());
    assert.equal(foot(el), hint);
    const app = page();
    app.mount(el);
    await nextTick();
    assert.equal(foot(el), then);
    app.unmount();
  }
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

test("465:C6 the list is shown in the top layer, out of the frames that cut, at the card", async () => {
  const shown: unknown[] = [];
  const original = HTMLElement.prototype.showPopover;
  HTMLElement.prototype.showPopover = function () { shown.push(this); };
  const box = (top: number) => () => ({ left: 100, right: 600, top, bottom: top + 80, width: 500, height: 80, x: 100, y: top, toJSON: () => ({}) });
  try {
    const m = await mount(Composer, { modelValue: "@" }, undefined, [[MENTIONS, source]]);
    const card = m.find(".composer__card") as HTMLElement;
    card.getBoundingClientRect = box(600) as never;
    const area = m.find("textarea") as HTMLTextAreaElement;
    area.value = "@"; area.setSelectionRange(1, 1);
    area.dispatchEvent(new Event("input", { bubbles: true }));
    await flush();
    const ul = m.find("[data-test=mentions]") as HTMLElement;
    const where = (top: number) => mentionsPlace({ left: 100, top, bottom: top + 80, width: 500 }, { width: ul.offsetWidth, height: ul.offsetHeight }, { width: innerWidth, height: innerHeight });
    assert.equal(ul.getAttribute("popover"), "manual");
    assert.deepEqual(shown, [ul]);
    assert.equal(ul.getAttribute("role"), "listbox");
    assert.ok(card.contains(ul), "it stays in the DOM, inside the card");
    assert.equal(ul.style.bottom, `${where(600).bottom}px`);
    assert.equal(ul.style.left, `${where(600).left}px`);
    card.getBoundingClientRect = box(300) as never;
    window.dispatchEvent(new Event("resize"));
    await flush();
    assert.equal(ul.style.bottom, `${where(300).bottom}px`);
    let measured = 0;
    card.getBoundingClientRect = (() => { measured++; return box(300)(); }) as never;
    ul.dispatchEvent(new Event("scroll"));   // the list's own scroll (it does not bubble, but a capture on the window hears it)
    assert.equal(measured, 0, "scrolling the list must not place it again: that would put its scroll back");
    window.dispatchEvent(new Event("scroll"));
    assert.equal(measured, 1, "another scroller moves the card: the list follows");
    area.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
    await flush();
    assert.equal(m.find("[data-test=mentions]"), null);
  } finally { HTMLElement.prototype.showPopover = original; }
});

test("no source, or a sign inside a word, suggests nothing", async () => {
  assert.equal((await typing("@re", null)).find("[data-test=mentions]"), null);
  assert.equal((await typing("jc@re")).find("[data-test=mentions]"), null);
});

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

const service = () => {
  const seen = reactive<Record<string, Reworded>>({});
  const calls = { ask: [] as RewordAsk[], cancel: [] as string[], forget: [] as string[] };
  const fake: RewordService & { calls: typeof calls; refuse?: string } = {
    seen, calls,
    ask: async (r) => { if (fake.refuse) throw new Error(fake.refuse); calls.ask.push(r); seen.s1 = { state: "working", text: "", why: "" }; return "s1"; },
    cancel: async (s) => { calls.cancel.push(s); Reflect.deleteProperty(seen, s); },
    forget: (s) => { calls.forget.push(s); Reflect.deleteProperty(seen, s); },
  };
  return fake;
};
const rewording = async (more: Record<string, unknown> = {}, svc = service()) => {
  pointer(true);
  const m = await mount(Composer, { modelValue: "bonjour a tous", surface: "card-brief", about: "board:b1", ...more }, undefined, [[REWORD, svc]]);
  return { ...m, svc, area: m.find("textarea") as HTMLTextAreaElement, button: () => m.find("[data-test=reword]") as HTMLButtonElement | null };
};
const click = async (el: Element | null) => { (el as HTMLElement).click(); await flush(); await flush(); };

test("without a provider there is no Reformuler", async () => {
  const { find } = await typed({ surface: "card-brief" });
  assert.equal(find("[data-test=reword]"), null);
});

test("Reformuler is inactive on an empty draft, active on text", async () => {
  assert.equal((await rewording({ modelValue: "  " })).button()?.hasAttribute("disabled"), true);
  assert.equal((await rewording()).button()?.hasAttribute("disabled"), false);
});

test("asking sends the draft, the word of the surface and what it points at; the field is frozen and can be cancelled", async () => {
  const r = await rewording();
  await click(r.button());
  assert.deepEqual(r.svc.calls.ask, [{ draft: "bonjour a tous", surface: "card-brief", about: "board:b1" }]);
  assert.equal(r.area.hasAttribute("readonly"), true);
  assert.ok(r.find("[data-test=reword-cancel]"));
  assert.equal(r.find("[data-test=reword]"), null, "no second request while one goes");
});

test("nothing is sent while the field is frozen or a proposal is shown: Enter, the chord and the button", async () => {
  const r = await rewording({ mode: "form" });
  await click(r.button());
  press(r.area, { ctrlKey: true });
  assert.equal(r.emitted.submit, undefined, "frozen");
  r.svc.seen.s1 = { state: "done", text: "Bonjour à tous.", why: "" };
  await flush();
  press(r.area, { ctrlKey: true });
  assert.equal(r.emitted.submit, undefined, "proposal shown");
  const conversation = await rewording();
  await click(conversation.button());
  conversation.find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(conversation.emitted.submit, undefined);
  assert.equal(conversation.find("button[type=submit]")?.hasAttribute("disabled"), true);
});

test("a held request says why, and the field stays frozen", async () => {
  const r = await rewording();
  await click(r.button());
  r.svc.seen.s1 = { state: "held", text: "", why: "le budget est atteint" };
  await flush();
  assert.match(r.find("[data-test=reword-why]")?.textContent ?? "", /le budget est atteint/);
  assert.equal(r.area.hasAttribute("readonly"), true);
});

test("cancelling stops the session and gives the field back with its text", async () => {
  const r = await rewording();
  await click(r.button());
  await click(r.find("[data-test=reword-cancel]"));
  assert.deepEqual(r.svc.calls.cancel, ["s1"]);
  assert.equal(r.area.hasAttribute("readonly"), false);
  assert.equal(r.emitted["update:modelValue"], undefined, "the text did not move");
});

test("a proposal is shown beside the original, which stays in the field", async () => {
  const r = await rewording();
  await click(r.button());
  r.svc.seen.s1 = { state: "done", text: "Bonjour à tous.", why: "" };
  await flush();
  assert.equal(r.find("[data-test=reword-proposal]")?.textContent?.includes("Bonjour à tous."), true);
  assert.equal(r.area.hasAttribute("readonly"), true);
  assert.ok(r.find("[data-test=reword-accept]") && r.find("[data-test=reword-reject]"));
});

const proposed = async (more: Record<string, unknown> = {}) => {
  const r = await rewording(more);
  await click(r.button());
  r.svc.seen.s1 = { state: "done", text: "Bonjour à tous.", why: "" };
  await flush();
  return r;
};

test("rejecting leaves the text intact and forgets the proposal; so does Escape", async () => {
  const r = await proposed();
  await click(r.find("[data-test=reword-reject]"));
  assert.equal(r.emitted["update:modelValue"], undefined);
  assert.deepEqual(r.svc.calls.forget, ["s1"]);
  assert.equal(r.find("[data-test=reword-proposal]"), null);
  assert.equal(r.area.hasAttribute("readonly"), false);
  const e = await proposed();
  const esc = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
  e.area.dispatchEvent(esc);
  await flush();
  assert.equal(e.find("[data-test=reword-proposal]"), null);
  assert.equal(e.emitted["update:modelValue"], undefined);
  assert.equal(esc.defaultPrevented, true);
});

test("accepting replaces the text; Ctrl/Cmd+Z puts the original back once, and only while the text is as accepted", async () => {
  const r = await proposed();
  await click(r.find("[data-test=reword-accept]"));
  assert.deepEqual(r.emitted["update:modelValue"]?.[0], ["Bonjour à tous."]);
  await r.set({ modelValue: "Bonjour à tous." });
  const undo = (init: KeyboardEventInit) => r.area.dispatchEvent(new KeyboardEvent("keydown", { key: "z", bubbles: true, cancelable: true, ...init }));
  undo({ metaKey: true });
  await flush();
  assert.deepEqual(r.emitted["update:modelValue"]?.[1], ["bonjour a tous"]);
  await r.set({ modelValue: "bonjour a tous" });
  const again = new KeyboardEvent("keydown", { key: "z", ctrlKey: true, bubbles: true, cancelable: true });
  r.area.dispatchEvent(again);
  assert.equal(again.defaultPrevented, false, "native undo is left alone once the original is back");
  assert.equal(r.emitted["update:modelValue"]?.length, 2);
});

test("after a typed change, Ctrl+Z is the browser's own", async () => {
  const r = await proposed();
  await click(r.find("[data-test=reword-accept]"));
  await r.set({ modelValue: "Bonjour à tous. Merci" });
  const e = new KeyboardEvent("keydown", { key: "z", ctrlKey: true, bubbles: true, cancelable: true });
  r.area.dispatchEvent(e);
  assert.equal(e.defaultPrevented, false);
  assert.equal(r.emitted["update:modelValue"]?.length, 1);
});

test("a failure says its reason and leaves the draft intact and editable", async () => {
  const r = await rewording();
  await click(r.button());
  r.svc.seen.s1 = { state: "failed", text: "", why: "la reformulation est vide" };
  await flush();
  assert.match(r.find("[data-test=reword-why]")?.textContent ?? "", /la reformulation est vide/);
  assert.equal(r.area.hasAttribute("readonly"), false);
  assert.equal(r.emitted["update:modelValue"], undefined);
  assert.equal(r.button()?.hasAttribute("disabled"), false, "it can be asked again");
});

test("a refused request says why and leaves the draft intact", async () => {
  const svc = service(); svc.refuse = "Debussy est en pause";
  const r = await rewording({}, svc);
  await click(r.button());
  assert.match(r.find("[data-test=reword-why]")?.textContent ?? "", /Debussy est en pause/);
  assert.equal(r.area.hasAttribute("readonly"), false);
});

test("the files joined do not move while the text is reworded", async () => {
  const r = await rewording({ files: [photo] });
  await click(r.button());
  assert.equal(r.findAll("[data-test=chip]").length, 1);
  assert.equal(r.emitted["update:files"], undefined);
});

const told: (() => void)[] = [];
const heard = () => { const events: ConsoleEvent[] = []; told.push(onConsoleEvent((e) => events.push(e))); return events; };

test("the root names its surface, a word of the code that an extension reads (ADR 0086)", async () => {
  const { find } = await typed({ surface: "card-brief" });
  assert.equal(find("[data-test=composer]")?.getAttribute("data-surface"), "card-brief");
});

test("Enter sends, and a listener hears it with the surface and the files waiting, and no text", async () => {
  const events = heard();
  const { area, emitted } = await typed({ surface: "card-brief", files: [photo, photo] });
  press(area, {});
  assert.equal(emitted.submit?.length, 1);
  assert.deepEqual(events, [{ type: "compose", surface: "card-brief", outcome: "sent", files: 2 }]);
});

test("the form's own submit, the button's, says it too; a composer bound to no files says 0", async () => {
  const events = heard();
  const { find, emitted } = await typed({ surface: "reply" });
  find("[data-test=composer]")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  assert.equal(emitted.submit?.length, 1);
  assert.deepEqual(events, [{ type: "compose", surface: "reply", outcome: "sent", files: 0 }]);
});

test("a composer in a form says it sent on Ctrl/Cmd+Enter", async () => {
  const events = heard();
  const { area } = await typed({ surface: "decision-note", mode: "form" });
  press(area, { ctrlKey: true });
  assert.deepEqual(events.map((e) => e.type === "compose" && e.outcome), ["sent"]);
});

test("nothing is said when nothing is sent: empty, busy, frozen, composing a word, Shift+Enter", async () => {
  const events = heard();
  for (const more of [{ modelValue: "  " }, { busy: true }]) press((await typed({ surface: "reply", ...more })).area, {});
  press((await typed({ surface: "reply" })).area, { shiftKey: true });
  press((await typed({ surface: "reply" })).area, { isComposing: true });
  const r = await rewording({ surface: "reply" });
  await click(r.button());
  events.length = 0;
  press(r.area, {});
  assert.equal(r.emitted.submit, undefined);
  assert.deepEqual(events, []);
});

test("Reformuler says it was asked, and accepting says it was accepted, each with the surface", async () => {
  const events = heard();
  const r = await proposed({ surface: "card-journal", files: [photo] });
  await click(r.find("[data-test=reword-accept]"));
  assert.deepEqual(events, [
    { type: "compose", surface: "card-journal", outcome: "reword-asked", files: 1 },
    { type: "compose", surface: "card-journal", outcome: "reword-accepted", files: 1 },
  ]);
});

test("rejecting a proposal, or a request refused, says nothing more; a listener at fault does not stop the send", async () => {
  const events = heard();
  told.push(onConsoleEvent(() => { throw new Error("an extension at fault"); }));
  const r = await proposed({ surface: "card-journal" });
  await click(r.find("[data-test=reword-reject]"));
  assert.deepEqual(events.map((e) => e.type === "compose" && e.outcome), ["reword-asked"]);
  press(r.area, {});
  assert.equal(r.emitted.submit?.length, 1);
});

const hosted = async (more: Record<string, unknown> = {}) => {
  pointer(true);
  let api: { focus: () => void } | null = null;
  const el = document.createElement("div");
  document.body.append(el);
  const app = createApp({ render: () => h(Composer, { ref: (r: unknown) => (api = r as typeof api), modelValue: "Trop lent.", surface: "decision-note", mode: "form", ...more }) });
  app.use(i18n);
  app.mount(el);
  await nextTick();
  return { api: api!, area: el.querySelector("textarea")!, done: () => { app.unmount(); el.remove(); } };
};

test("focus() puts the caret at the end of the text", async () => {
  const { api, area, done } = await hosted();
  api.focus();
  assert.ok(document.activeElement === area);
  assert.equal(area.selectionStart, 10);
  assert.equal(area.selectionEnd, 10);
  done();
});

test("an aria-describedby given joins the hint's", async () => {
  const { area, done } = await hosted({ "aria-describedby": "x" });
  await nextTick();
  const ids = area.getAttribute("aria-describedby")!.split(" ");
  assert.equal(ids[0], "x");
  assert.equal(ids.length, 2);
  assert.equal(document.getElementById(ids[1]!)?.getAttribute("data-test"), "composer-hint");
  done();
});

const named = (name: string) => new File(["x"], name, { type: "image/png" });

test("628:C2 628:C4 a long name keeps its last 12 signs apart, and is whole in the text and the title", async () => {
  const long = "Capture d’écran 2026-12-22 à 11.42.07.png";
  const { findAll } = await mount(Composer, props([named(long), named(long.normalize("NFD"))]));
  for (const chip of findAll("[data-test=chip]")) {
    assert.equal(chip.querySelector(".composer__file-end")?.textContent, "11.42.07.png");
    assert.equal(chip.querySelector(".composer__file-name")?.textContent, long);
    assert.equal(chip.getAttribute("title")?.normalize("NFC"), long);
  }
});

test("628:C3 628:C5 the cross removes its own file and leaves the others as they were; the press keeps the focus and the click stays inside", async () => {
  const three = [named("a.png"), named("compte_rendu_atelier_pastilles_version_finale.pdf"), named("c.png")];
  const { findAll, emitted } = await mount(Composer, props(three));
  const cross = findAll("[data-test=chip-remove]")[1] as HTMLButtonElement;
  assert.equal(cross.type, "button");
  const press = new MouseEvent("mousedown", { bubbles: true, cancelable: true });
  cross.dispatchEvent(press);
  assert.equal(press.defaultPrevented, true);
  let outside = 0;
  const count = () => { outside++; };
  document.addEventListener("click", count);
  cross.click();
  document.removeEventListener("click", count);
  assert.equal(outside, 0);
  const [left] = emitted["update:files"]![0] as [File[]];
  assert.equal(left.length, 2);
  assert.equal(left[0], three[0]);
  assert.equal(left[1], three[2]);
  assert.equal(left[1]!.name, "c.png");
});

test("628:C3 at the keyboard, a removal hands the focus to the next cross, else the previous, else the field", async () => {
  const [a, b, c] = [named("a.png"), named("b.png"), named("c.png")];
  // As a v-model does: the list comes back while the event is being emitted.
  const bound = { ...props([a, b, c]), "onUpdate:files": (left: File[]) => { void m.set({ files: left }); } };
  const m = await mount(Composer, bound);
  const { find, findAll } = m;
  const removeAt = async (i: number) => {
    const cross = findAll("[data-test=chip-remove]")[i] as HTMLElement;
    cross.focus();
    cross.click();
    await new Promise((r) => setTimeout(r));
  };
  await removeAt(1);
  assert.ok(document.activeElement === findAll("[data-test=chip-remove]")[1]);
  assert.equal(document.activeElement?.getAttribute("aria-label"), "Retirer c.png");
  await removeAt(1);
  assert.ok(document.activeElement === findAll("[data-test=chip-remove]")[0]);
  await removeAt(0);
  assert.ok(document.activeElement === find("textarea"));
});
