// On Reka's own parts, put together as Nuxt UI does: what a trigger carries and where Reka looks for its element are Reka's, and these tests say when they move.
import { beforeEach, test } from "node:test";
import assert from "node:assert/strict";
import { realpathSync } from "node:fs";
import { createRequire } from "node:module";
import { createSSRApp, defineComponent, h, nextTick, type Component } from "vue";
import { renderToString } from "vue/server-renderer";
import { mount } from "../../test/mount.ts";
import { whenWanted } from "./overlay.ts";

/* Reka is a dependency of Nuxt UI, not of the console: it is found from where Nuxt UI is. */
const nuxtUi = createRequire(realpathSync(new URL("../../node_modules/@nuxt/ui/package.json", import.meta.url)));
const reka = (await import(nuxtUi.resolve("reka-ui").replace(/index\.cjs$/, "index.js"))) as Record<string, Component>;

let made = 0;   // how many overlays were set up
beforeEach(() => { made = 0; });

/** An overlay as Nuxt UI puts one together: its trigger in the default slot, if the page gives one, and its content in a portal. */
const overlay = (name: string) => defineComponent({
  inheritAttrs: false,
  setup(_, { attrs, slots }) {
    made++;
    return () => {
      const { class: given, disabled, mode: _mode, ...root } = attrs;
      return h(reka[`${name}Root`]!, name === "Tooltip" ? { ...root, disabled, delayDuration: 0 } : root, {
        default: ({ open }: { open: boolean }) => [
          slots.default && h(reka[`${name}Trigger`]!, { asChild: true, class: given, ...(name === "DropdownMenu" && { disabled }) }, { default: () => slots.default!({ open }) }),
          h(reka[`${name}Portal`]!, null, { default: () => h(reka[`${name}Content`]!, { "data-content": "", ...(name === "Dialog" && { "aria-describedby": undefined }) }, {
            default: () => [name === "Dialog" && h(reka.DialogTitle!, null, { default: () => "Open" }), slots.content?.()],
          }) }),
        ],
      });
    };
  },
});
const slots = { default: () => h("button", { "data-in": "", class: "mine" }, "Open"), content: () => h("input", { "data-field": "" }) };
const inProvider = (one: () => unknown) => defineComponent({ setup: () => () => h(reka.TooltipProvider!, null, { default: one }) });
const attributes = (el: Element) => Object.fromEntries([...el.attributes].filter((a) => a.name !== "id").map((a) => [a.name, a.value]));
const fire = (el: Element, type: string, more = {}) => el.dispatchEvent(Object.assign(new Event(type), { pointerType: "mouse", buttons: 0, ...more }));

const opened = () => !!document.querySelector("[data-content]");
const focusIn = () => !!document.querySelector("[data-content]")?.contains(document.activeElement);
const turn = (ms = 5) => new Promise((r) => setTimeout(r, ms));
/** Waits for what Reka does in its own time: it loads a content the first time, and moves the focus after a turn. */
async function until(what: string, holds: () => boolean) {
  for (let i = 0; !holds(); i++) { if (i > 600) assert.fail(`never: ${what}`); await turn(); }
}
const escape = async () => { document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true })); await until("closed", () => !opened()); };

for (const [name, kind, more] of [
  ["Popover", "popover", {}], ["HoverCard", "popover", { mode: "hover" }], ["DropdownMenu", "menu", {}], ["DropdownMenu", "menu", { disabled: true }],
  ["Tooltip", "tooltip", {}], ["Tooltip", "tooltip", { disabled: true }], ["Dialog", "dialog", {}],
] as const) test(`the trigger of a ${name} ${JSON.stringify(more)} not made is drawn alone, with what Reka gives that of a closed one`, async () => {
  const drawn = async (one: Component) => attributes((await mount(inProvider(() => h(one, { class: "given", ...more }, slots)))).find("[data-in]")!);
  const alone = await drawn(whenWanted(overlay(name), kind));
  assert.equal(made, 0);
  assert.deepEqual(alone, await drawn(overlay(name)));
  assert.equal(alone.class, "given mine");
});

for (const [name, kind] of [["Popover", "popover"], ["DropdownMenu", "menu"], ["Dialog", "dialog"]] as const) test(`the press that makes a ${name} opens it: the same trigger, the focus in it, given back by Escape`, async () => {
  const { find } = await mount(whenWanted(overlay(name), kind), {}, slots);
  const trigger = find("[data-in]") as HTMLElement;
  trigger.focus();   // as the keyboard does before it presses
  trigger.click();
  await until("the focus in", focusIn);
  assert.ok(find("[data-in]") === trigger, "the same element");
  assert.deepEqual(["aria-expanded", "data-state", "aria-controls"].map((a) => trigger.getAttribute(a)), ["true", "open", document.querySelector("[data-content]")!.id]);
  await escape();
  await until("the focus back", () => document.activeElement === trigger);
  assert.deepEqual([trigger.getAttribute("aria-expanded"), made], ["false", 1]);
  trigger.click();
  await until("open again", opened);
  assert.equal(made, 1, "it was kept");
});

test("a pointer that comes near, or the keyboard that reaches the trigger, makes it closed; the press on the trigger of an open one closes it", async () => {
  for (const wake of [(el: HTMLElement) => fire(el, "pointerenter"), (el: HTMLElement) => el.focus()]) {
    made = 0;
    const { find, unmount } = await mount(whenWanted(overlay("Popover"), "popover"), {}, slots);
    const trigger = find("[data-in]") as HTMLElement;
    wake(trigger);
    await turn();
    assert.deepEqual([made, opened(), trigger.getAttribute("aria-expanded"), find("[data-in]") === trigger], [1, false, "false", true]);
    trigger.click();
    await until("open", opened);
    trigger.dispatchEvent(new Event("pointerdown", { bubbles: true }));
    trigger.click();
    await until("closed", () => !opened());
    unmount();
  }
});

test("one that opens under the pointer keeps its delay from the pointer that makes it, and stays closed if it leaves before", async () => {
  const { find } = await mount(whenWanted(overlay("HoverCard"), "popover"), { mode: "hover", openDelay: 300 }, slots);
  const trigger = find("[data-in]")!;
  fire(trigger, "pointerenter");
  await nextTick();
  fire(trigger, "pointerleave");
  await turn(350);
  assert.deepEqual([made, trigger.getAttribute("data-state")], [1, "closed"]);
  const from = performance.now();
  fire(trigger, "pointerenter");
  await until("open", () => trigger.getAttribute("data-state") === "open");
  assert.ok(performance.now() - from > 290);
});

test("a tooltip is made by the pointer that enters or the keyboard that reaches its trigger, whose press and focus are not lost", async () => {
  const { find } = await mount(inProvider(() => h(whenWanted(overlay("Tooltip"), "tooltip"), null, slots)));
  const trigger = find("[data-in]") as HTMLElement;
  fire(trigger, "pointerenter", { pointerType: "touch", buttons: 1 });   // a finger that presses it
  await turn();
  assert.deepEqual([made, find("[data-in]") === trigger, opened()], [1, true, false]);
  trigger.focus();
  await until("the keyboard's", opened);
  assert.deepEqual([document.activeElement === trigger, trigger.getAttribute("aria-describedby")], [true, document.querySelector("[role=tooltip]")!.id]);
  trigger.blur();
  await until("closed", () => !opened());
  fire(trigger, "pointermove");
  await until("the pointer's", opened);
});

test("disabled, it is not made and opens nothing; enabled again, it does", async () => {
  const { find, set } = await mount(whenWanted(overlay("Popover"), "popover"), { disabled: true }, slots);
  const trigger = find("[data-in]") as HTMLElement;
  fire(trigger, "pointerenter");
  trigger.click();
  await turn();
  assert.deepEqual([made, opened()], [0, false]);
  await set({ disabled: false });
  trigger.click();
  await until("open", opened);
  assert.deepEqual([made, find("[data-in]") === trigger], [1, true]);
});

test("one the page opens is made then, and kept; without a trigger it draws nothing before", async () => {
  for (const [given, drawn] of [[slots, 1], [{ content: slots.content }, 0]] as const) {
    made = 0;
    const { findAll, set, unmount } = await mount(whenWanted(overlay("Dialog"), "dialog"), { open: false }, given);
    assert.deepEqual([made, findAll("*").length], [0, drawn]);
    await set({ open: true });
    await until("the focus in", focusIn);
    await set({ open: false });
    await until("closed", () => !opened());
    await set({ open: true });
    await until("open again", opened);
    assert.equal(made, 1);
    unmount();
  }
});

test("the trigger follows the row that draws it, moves with it, and keeps the page's `ref`", async () => {
  const Popover = whenWanted(overlay("Popover"), "popover"), refs: Record<string, unknown> = {};
  /* As a `v-for` does, the slots of a row close over it: a row that changes hands new ones. */
  const List = defineComponent({
    props: { rows: { type: Array<{ id: string; said: string }>, required: true } },
    setup: (p) => () => h("ul", p.rows.map(({ id, said }) => h(Popover, { key: id }, { default: () => h("button", { ref: (el) => { refs[id] = el; } }, said), content: () => h("input", { "data-field": id }) }))),
  });
  const row = (id: string, said = id) => ({ id, said });
  const { findAll, set } = await mount(List, { rows: [row("a"), row("b")] });
  const [a, b] = findAll("button") as HTMLElement[];
  assert.ok(refs.a === a && refs.b === b);
  await set({ rows: [row("a", "a, later"), row("b")] });
  assert.deepEqual([a!.textContent, b!.textContent], ["a, later", "b"]);
  for (const rows of [[row("a"), row("b")], [row("b"), row("a")]]) {
    await set({ rows });
    a!.focus();
    a!.click();
    await until("the focus in", focusIn);
    assert.equal(document.activeElement!.getAttribute("data-field"), "a");
    await escape();
    await until("the focus back on the row's own trigger", () => document.activeElement === a);
  }
  await set({ rows: [row("a", "a, made")] });
  assert.deepEqual(findAll("button").map((el) => [el.textContent, el === a]), [["a, made", true]]);
});

test("a list whose overlays are made is put in another order: each trigger goes to its place, and opens its own", async () => {
  const Popover = whenWanted(overlay("Popover"), "popover");
  const List = defineComponent({
    props: { ids: { type: Array<string>, required: true } },
    setup: (p) => () => h("div", p.ids.map((id) => h(Popover, { key: id }, { default: () => h("button", null, id), content: () => h("input", { "data-field": id }) }))),
  });
  const { findAll, set } = await mount(List, { ids: ["a", "b", "c"] });
  const buttons = () => findAll("button") as HTMLElement[], first = buttons();
  for (const el of first) fire(el, "pointerenter");
  await nextTick();
  assert.equal(made, 3);
  for (const ids of [["c", "a", "b"], ["b", "c", "a"], ["a", "c"]]) {
    await set({ ids });
    assert.deepEqual(buttons().map((el) => el.textContent), ids);
    assert.ok(buttons().every((el) => first.includes(el)), "the same elements");
    for (const el of buttons()) {
      el.focus();
      el.click();
      await until("the focus in", focusIn);
      assert.deepEqual([document.activeElement!.getAttribute("data-field"), el.getAttribute("aria-controls")], [el.textContent, document.querySelector("[data-content]")!.id]);
      await escape();
      await until("the focus back on its trigger", () => document.activeElement === el);
    }
  }
});

test("the server draws the trigger alone, and the page hydrates onto it", async () => {
  const page = () => createSSRApp({ render: () => h("p", [h(whenWanted(overlay("Popover"), "popover"), { class: "given" }, slots), h(whenWanted(overlay("Dialog"), "dialog"), {}, { content: slots.content })]) });
  const el = document.createElement("div");
  el.innerHTML = await renderToString(page());
  assert.equal(made, 0);
  const trigger = el.querySelector("[data-in]"), said: unknown[] = [], { warn, error } = console;
  console.warn = console.error = (...a: unknown[]) => { said.push(a[0]); };
  const app = page();
  try { app.mount(el); await nextTick(); } finally { Object.assign(console, { warn, error }); }
  assert.deepEqual([said, el.querySelector("[data-in]") === trigger], [[], true]);
  app.unmount();
});
