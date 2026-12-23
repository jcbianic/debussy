// Components from outside the console (Nuxt, Nuxt UI), reduced to the element they draw: a presenter's test checks the presenter, not them. One
// missing here fails the import, naming it: add it.
import { computed, defineComponent, h, provide, useId } from "vue";
export { Teleport } from "vue";   // the real one too: a section's body moved into the rail's popover is what its test looks at
export { Transition } from "vue";   // the real one: a presenter's test sees its hooks (before-enter, after-enter) as the browser runs them

const element = (name, tag, props, attrs) => defineComponent({
  name, props, emits: ["update:modelValue"],
  setup: (p, { slots, emit }) => () => h(tag, attrs(p, emit), slots.default?.()),
});
const field = (emit) => (e) => emit("update:modelValue", e.target.value);

const address = (to) => (typeof to === "string" ? to : `${to.path ?? ""}${to.query && Object.keys(to.query).length ? `?${new URLSearchParams(to.query)}` : ""}${to.hash ?? ""}`);
const Link = element("NuxtLink", "a", ["to", "replace"], (p) => ({ href: address(p.to), "data-replace": p.replace === undefined || p.replace === false ? undefined : "" }));
/* `custom`, as Nuxt UI's own link asks: its slot draws the `<a>`, from the address it is given. */
export const NuxtLink = Object.assign((p, { slots }) => ("custom" in p ? slots.default({ href: address(p.to) }) : h(Link, p, slots)), { inheritAttrs: false });
export const UIcon = element("UIcon", "span", ["name"], (p) => ({ "data-icon": p.name }));
export const TransitionGroup = element("TransitionGroup", "div", ["tag", "name"], () => ({}));
// As Nuxt UI's: a `type="number"` field gives a number as soon as what is typed reads as one, else the text.
const typed = (emit) => (e) => {
  const { type, value } = e.target;
  const n = parseFloat(value);
  emit("update:modelValue", type === "number" && !Number.isNaN(n) ? n : value);
};
export const UInput = element("UInput", "input", ["modelValue"], (p, emit) => ({ value: p.modelValue, onInput: typed(emit) }));
export const UTextarea = element("UTextarea", "textarea", ["modelValue"], (p, emit) => ({ value: p.modelValue, onInput: field(emit) }));
// A function, as the console's own (app/components/UButton.ts): a `ref` on it is its element.
export const UButton = Object.assign((p, { slots }) => p.to
  ? h("a", { href: p.to }, [p.label, slots.default?.()])
  : h("button", { type: p.type ?? "button", disabled: p.disabled || p.loading, "data-icon": p.icon }, [p.label, slots.default?.()]), { props: ["label", "icon", "loading", "disabled", "type", "to"] });
export const UTooltip = element("UTooltip", "span", ["text", "content", "disabled", "kbds", "ui"], (p) => ({ "data-tip": p.text, "data-ui-content": p.ui?.content, "data-kbds": p.kbds?.join(" "), "data-disabled": p.disabled ? "" : undefined }));
export const ClientOnly = element("ClientOnly", "div", [], () => ({ "data-client-only": "" }));   // marked, so that a test says what the server does not draw
export const USkeleton = element("USkeleton", "div", [], () => ({ "data-skeleton": "" }));
export const UKbd = element("UKbd", "kbd", ["value"], (p) => ({ textContent: p.value }));
/* Its label points to an id (`data-for`), which `useFormField` (test/nuxt.ts) gives the input that asks. */
export const UFormField = defineComponent({
  name: "UFormField", props: ["label"],
  setup: (p, { slots }) => { const id = useId(); provide("form-field", computed(() => id)); return () => h("div", { "data-for": id, "data-label": p.label }, slots.default?.()); },
});
export const UAlert = element("UAlert", "p", ["title"], (p) => ({ role: "alert", textContent: p.title }));
export const UPopover = defineComponent({
  name: "UPopover", props: ["open", "content", "mode"], emits: ["update:open"],
  setup: (p, { slots, emit }) => () => h("div", { "data-popover": "", "data-open": p.open ? "" : undefined, onMouseenter: () => emit("update:open", true), onMouseleave: () => emit("update:open", false) }, [slots.default?.(), slots.content?.()]),
});
export const UModal = defineComponent({
  name: "UModal", props: ["open", "title", "description"],
  setup: (p, { slots }) => () => h("div", { "data-modal": p.title }, [slots.default?.(), slots.body?.(), slots.content?.()]),
});
export const UDropdownMenu = defineComponent({
  name: "UDropdownMenu", props: ["items", "content", "open"], emits: ["update:open"],
  setup: (p, { slots }) => () => h("span", [slots.default?.(), h("nav", { "data-menu": "" }, (p.items ?? []).flat().map((i) => h(i.to ? "a" : "span", { href: i.to === undefined ? undefined : address(i.to), "data-menu-item": i.label, "data-disabled": i.disabled ? "" : undefined, onClick: () => i.onSelect?.() }, slots.item ? slots.item({ item: i }) : i.label)))]),
});
export const UCommandPalette = defineComponent({
  name: "UCommandPalette", props: ["groups", "placeholder", "close", "searchTerm"], emits: ["update:modelValue", "update:open", "update:searchTerm"],
  setup: (p, { emit, slots }) => () => h("div", { "data-palette": "" }, [
    h("input", { "data-search": "", value: p.searchTerm, onInput: (e) => emit("update:searchTerm", e.target.value) }),
    ...(p.groups ?? []).map((g) => h("section", { "data-group": g.label, "data-ignore-filter": g.ignoreFilter ? "" : undefined }, g.items.map((i) =>
      h("button", { type: "button", role: "option", "data-item": i.id, "data-icon": i.icon, "data-kbds": i.kbds.join(" "), "data-prefix": i.prefix, "data-suffix": i.suffix, onClick: () => emit("update:modelValue", i) }, i.label)))),
    p.groups?.length ? null : h("p", { "data-empty": "" }, slots.empty?.()),
    h("button", { type: "button", "data-close": "", onClick: () => emit("update:open", false) }),
  ]),
});
/* Escape asks `content.onEscapeKeyDown` first, then closes (`update:open`) unless that call prevented it, as the real one does. */
export const USlideover = defineComponent({
  name: "USlideover", props: ["open", "title", "description", "ui", "content"], emits: ["update:open"],
  setup: (p, { slots, emit }) => {
    const escape = (e) => { if (e.key !== "Escape") return; p.content?.onEscapeKeyDown?.(e); if (!e.defaultPrevented) emit("update:open", false); };
    const close = () => emit("update:open", false);
    return () => h("div", { "data-slideover": p.title, "data-ui-content": p.ui?.content, onKeydown: escape }, slots.content ? slots.content({ close }) : [slots.default?.(), slots.title ? h("div", { "data-title": "" }, slots.title()) : null, h("p", { "data-description": "" }, slots.description ? slots.description() : p.description), slots.actions?.(), slots.body?.(), slots.footer?.()]);
  },
});
