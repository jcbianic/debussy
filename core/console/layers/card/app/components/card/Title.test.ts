import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Title from "./Title.vue";

const base = { title: "Une idée", editable: true, busy: false, failure: "" };
const pencil = (m: Awaited<ReturnType<typeof mount>>) => m.find("[data-test=card-title-edit]") as HTMLButtonElement | null;
const field = (m: Awaited<ReturnType<typeof mount>>) => m.find("[data-test=card-title-field]") as HTMLInputElement | null;
const button = (m: Awaited<ReturnType<typeof mount>>, name: string) => m.find(`[aria-label="${name}"]`) as HTMLButtonElement | null;
const edit = async (m: Awaited<ReturnType<typeof mount>>) => { pencil(m)!.click(); await nextTick(); await nextTick(); return field(m)!; };
const key = (el: HTMLElement, k: string) => el.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }));

test("at rest: the title and a pencil named for what it does, none on an archived card", async () => {
  const m = await mount(Title, base);
  assert.equal(m.find("[data-test=card-title]")!.textContent, "Une idée");
  assert.equal(pencil(m)!.getAttribute("aria-label"), "Renommer la carte");
  assert.equal(field(m), null);
  await m.set({ editable: false });
  assert.equal(pencil(m), null);
  assert.equal(m.find("[data-test=card-title]")!.textContent, "Une idée");
  m.unmount();
});

test("the pencil opens a field filled with the title, named, bounded to 120, focused and selected", async () => {
  const m = await mount(Title, base);
  const input = await edit(m);
  assert.equal(input.value, "Une idée");
  assert.equal(input.getAttribute("aria-label"), "Titre de la carte");
  assert.equal(input.getAttribute("maxlength"), "120");
  assert.equal(document.activeElement, input);
  assert.equal([input.selectionStart, input.selectionEnd].join("-"), "0-8");
  assert.equal(pencil(m), null);
  m.unmount();
});

test("Enter sends the title trimmed; the field is not closed by the presenter, the page says when it is done", async () => {
  const m = await mount(Title, base);
  const input = await edit(m);
  input.value = "  Un titre précis ";
  input.dispatchEvent(new Event("input"));
  key(input, "Enter");
  assert.deepEqual(m.emitted.rename, [["Un titre précis"]]);
  m.unmount();
});

test("Escape leaves it as it was, sends nothing and gives the focus back to the pencil", async () => {
  const m = await mount(Title, base);
  const input = await edit(m);
  input.value = "Autre";
  input.dispatchEvent(new Event("input"));
  key(input, "Escape");
  await nextTick(); await nextTick();
  assert.equal(m.emitted.rename, undefined);
  assert.equal(field(m), null);
  assert.equal(m.find("[data-test=card-title]")!.textContent, "Une idée");
  assert.equal(document.activeElement, pencil(m));
  assert.equal((await edit(m)).value, "Une idée", "the next edit starts from the title, not from the abandoned text");
  m.unmount();
});

test("an empty or unchanged title sends nothing and closes as a cancel does", async () => {
  const m = await mount(Title, base);
  for (const typed of ["   ", " Une idée "]) {
    const input = await edit(m);
    input.value = typed;
    input.dispatchEvent(new Event("input"));
    key(input, "Enter");
    await nextTick(); await nextTick();
    assert.equal(field(m), null);
  }
  assert.equal(m.emitted.rename, undefined);
  m.unmount();
});

test("losing the focus cancels, but not when it moves to the save or cancel buttons", async () => {
  const m = await mount(Title, base);
  let input = await edit(m);
  input.value = "Autre";
  input.dispatchEvent(new Event("input"));
  m.find(".card-title")!.dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: null }));
  await nextTick();
  assert.notEqual(field(m), null, "the pencil, removed as the editor opens, loses its focus: that is not leaving the editor");
  input.dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: button(m, "Enregistrer le titre") }));
  await nextTick();
  assert.notEqual(field(m), null, "the focus went to a button of the editor");
  input.dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: null }));
  await nextTick(); await nextTick();
  assert.equal(field(m), null);
  assert.equal(m.emitted.rename, undefined, "nothing is sent by leaving");
  input = await edit(m);
  assert.equal(input.value, "Une idée");
  m.unmount();
});

test("the save button sends, the cancel button does not; neither takes the focus off the field on press", async () => {
  const m = await mount(Title, base);
  const input = await edit(m);
  input.value = "Autre";
  input.dispatchEvent(new Event("input"));
  const press = new MouseEvent("mousedown", { bubbles: true, cancelable: true });
  button(m, "Enregistrer le titre")!.dispatchEvent(press);
  assert.equal(press.defaultPrevented, true, "a press must not blur the field: the click would be lost");
  button(m, "Enregistrer le titre")!.click();
  assert.deepEqual(m.emitted.rename, [["Autre"]]);
  button(m, "Annuler")!.click();
  await nextTick(); await nextTick();
  assert.equal(field(m), null);
  assert.equal(m.emitted.rename!.length, 1);
  m.unmount();
});

test("while it is sent the field and the buttons are off and nothing is sent twice", async () => {
  const m = await mount(Title, base);
  const input = await edit(m);
  input.value = "Autre";
  input.dispatchEvent(new Event("input"));
  await m.set({ busy: true });
  assert.equal(input.disabled, true);
  assert.equal(button(m, "Enregistrer le titre")!.disabled, true);
  assert.equal(button(m, "Annuler")!.disabled, true);
  key(input, "Enter");
  input.dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: null }));
  assert.equal(m.emitted.rename, undefined);
  assert.notEqual(field(m), null, "leaving while it goes does not close it");
  m.unmount();
});

test("a send that went through closes it and the focus returns to the pencil; a refusal keeps it open with its why and the text", async () => {
  const m = await mount(Title, base);
  let input = await edit(m);
  input.value = "x";
  input.dispatchEvent(new Event("input"));
  await m.set({ busy: true });
  await m.set({ busy: false, failure: "titre invalide : une ligne, 120 caractères au plus" });
  const why = m.find("[role=alert]")!;
  assert.match(why.textContent!, /titre invalide/);
  assert.equal(field(m), input);
  assert.equal(input.value, "x");
  await nextTick();
  assert.ok(document.activeElement === input, "the field takes the focus back, to correct the title from the keyboard");
  await m.set({ busy: true, failure: "" });
  await m.set({ title: "x", busy: false });
  await nextTick(); await nextTick();
  assert.equal(field(m), null);
  assert.equal(m.find("[data-test=card-title]")!.textContent, "x");
  assert.equal(document.activeElement, pencil(m));
  input = await edit(m);
  assert.equal(input.value, "x");
  m.unmount();
});

test("an editor open on an archived card closes: there is nothing to rename", async () => {
  const m = await mount(Title, base);
  await edit(m);
  await m.set({ editable: false });
  assert.equal(field(m), null);
  m.unmount();
});

test("the why of a refused send is shown for that send alone: not again when the editor is opened anew", async () => {
  const m = await mount(Title, base);
  const input = await edit(m);
  input.value = "x";
  input.dispatchEvent(new Event("input"));
  await m.set({ busy: true });
  await m.set({ busy: false, failure: "titre invalide : il ne peut pas être vide" });
  assert.notEqual(m.find("[role=alert]"), null);
  key(input, "Escape");
  await nextTick(); await nextTick();
  await edit(m);
  assert.equal(m.find("[role=alert]"), null, "the page still holds the old failure; the editor must not show it");
  m.unmount();
});

test("an Enter that ends a composition (IME) sends nothing", async () => {
  const m = await mount(Title, base);
  const input = await edit(m);
  input.value = "Un titre";
  input.dispatchEvent(new Event("input"));
  input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", isComposing: true, bubbles: true, cancelable: true }));
  assert.equal(m.emitted.rename, undefined);
  assert.notEqual(field(m), null);
  m.unmount();
});

test("a provisional title is marked for the style to dim it, once given it is not", async () => {
  const m = await mount(Title, { ...base, provisional: true });
  assert.equal(m.find(".card-title")!.hasAttribute("data-provisional"), true);
  await m.set({ provisional: false });
  assert.equal(m.find(".card-title")!.hasAttribute("data-provisional"), false);
  m.unmount();
});

test("the title is one block that gives way alone, with its whole text in `title`; the pencil is outside it, so an ellipsis never cuts it", async () => {
  const long = "Un titre de carte si long qu'il ne tient pas sur une ligne d'en-tête, et qu'on lit en entier à l'infobulle";
  const m = await mount(Title, { ...base, title: long });
  const text = m.find("[data-test=card-title]")!;
  assert.equal(text.getAttribute("title"), long);
  assert.ok(!text.contains(pencil(m)), "the pencil sits in the truncated block");
  assert.equal(pencil(m)!.parentElement, text.parentElement);
});
