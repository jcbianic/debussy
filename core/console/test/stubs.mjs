// The components from outside the console (Nuxt, Nuxt UI), reduced to the element they draw: a presenter's test checks the presenter,
// not them. A presenter that uses one missing here fails to import, naming it: add it.
import { defineComponent, h } from "vue";
export { Teleport } from "vue";   // the real one too: a section's body moved into the rail's popover is what its test looks at
export { Transition } from "vue";   // the real one: a presenter's test sees its hooks (before-enter, after-enter) as the browser runs them

const element = (name, tag, props, attrs) => defineComponent({
  name, props, emits: ["update:modelValue"],
  setup: (p, { slots, emit }) => () => h(tag, attrs(p, emit), slots.default?.()),
});
const field = (emit) => (e) => emit("update:modelValue", e.target.value);

/** A link: its `to` is an address or a route (`{ query, hash }`, drawn as `?query#hash`); `replace` shows as an attribute. */
const address = (to) => (typeof to === "string" ? to : `${to.path ?? ""}${to.query && Object.keys(to.query).length ? `?${new URLSearchParams(to.query)}` : ""}${to.hash ?? ""}`);
export const NuxtLink = element("NuxtLink", "a", ["to", "replace"], (p) => ({ href: address(p.to), "data-replace": p.replace === undefined || p.replace === false ? undefined : "" }));
export const UIcon = element("UIcon", "span", ["name"], (p) => ({ "data-icon": p.name }));
/** A group that animates its children, reduced to the `div` that holds them. */
export const TransitionGroup = element("TransitionGroup", "div", ["tag", "name"], () => ({}));
export const UInput = element("UInput", "input", ["modelValue"], (p, emit) => ({ value: p.modelValue, onInput: field(emit) }));
export const UTextarea = element("UTextarea", "textarea", ["modelValue"], (p, emit) => ({ value: p.modelValue, onInput: field(emit) }));
export const UButton = defineComponent({
  name: "UButton", props: ["label", "icon", "loading", "disabled", "type", "to"],
  setup: (p, { slots }) => () => p.to
    ? h("a", { href: p.to }, [p.label, slots.default?.()])
    : h("button", { type: p.type ?? "button", disabled: p.disabled || p.loading, "data-icon": p.icon }, [p.label, slots.default?.()]),
});
export const UTooltip = element("UTooltip", "span", ["text", "content", "disabled", "kbds", "ui"], (p) => ({ "data-tip": p.text, "data-ui-content": p.ui?.content, "data-kbds": p.kbds?.join(" "), "data-disabled": p.disabled ? "" : undefined }));
/** What only the browser draws: its default slot, as the browser has it (the fallback is for the server). */
export const ClientOnly = element("ClientOnly", "div", [], () => ({ "data-client-only": "" }));   // marked, so that a test says what the server does not draw
export const USkeleton = element("USkeleton", "div", [], () => ({ "data-skeleton": "" }));
export const UKbd = element("UKbd", "kbd", ["value"], (p) => ({ textContent: p.value }));
export const UFormField = element("UFormField", "label", ["label"], (p) => ({ "data-label": p.label }));
export const UAlert = element("UAlert", "p", ["title"], (p) => ({ role: "alert", textContent: p.title }));
/** A popover drawn open: its trigger (default slot) then its content. A pointer entering or leaving it opens or closes it (the hover mode's). */
export const UPopover = defineComponent({
  name: "UPopover", props: ["open", "content", "mode"], emits: ["update:open"],
  setup: (p, { slots, emit }) => () => h("div", { "data-popover": "", "data-open": p.open ? "" : undefined, onMouseenter: () => emit("update:open", true), onMouseleave: () => emit("update:open", false) }, [slots.default?.(), slots.content?.()]),
});
/** A dialog drawn open: its trigger (default slot) then its body, or its whole content. */
export const UModal = defineComponent({
  name: "UModal", props: ["open", "title", "description"],
  setup: (p, { slots }) => () => h("div", { "data-modal": p.title }, [slots.default?.(), slots.body?.(), slots.content?.()]),
});
/** A menu: its trigger (default slot), then a link per item (a span when it has no address) in `data-menu`, drawn by the `item` slot when there is one; a click on one calls its `onSelect`. */
export const UDropdownMenu = defineComponent({
  name: "UDropdownMenu", props: ["items", "content"],
  setup: (p, { slots }) => () => h("span", [slots.default?.(), h("nav", { "data-menu": "" }, (p.items ?? []).flat().map((i) => h(i.to ? "a" : "span", { href: i.to === undefined ? undefined : address(i.to), "data-menu-item": i.label, "data-disabled": i.disabled ? "" : undefined, onClick: () => i.onSelect?.() }, slots.item ? slots.item({ item: i }) : i.label)))]),
});
/** A command palette: a list per group (its label), a button per item (its label, its keys) that chooses it, and its close button. */
export const UCommandPalette = defineComponent({
  name: "UCommandPalette", props: ["groups", "placeholder", "close", "searchTerm"], emits: ["update:modelValue", "update:open", "update:searchTerm"],
  setup: (p, { emit, slots }) => () => h("div", { "data-palette": "" }, [
    h("input", { "data-search": "", value: p.searchTerm, onInput: (e) => emit("update:searchTerm", e.target.value) }),
    ...(p.groups ?? []).map((g) => h("section", { "data-group": g.label, "data-ignore-filter": g.ignoreFilter ? "" : undefined }, g.items.map((i) =>
      h("button", { type: "button", "data-item": i.id, "data-icon": i.icon, "data-kbds": i.kbds.join(" "), "data-prefix": i.prefix, "data-suffix": i.suffix, onClick: () => emit("update:modelValue", i) }, i.label)))),
    p.groups?.length ? null : h("p", { "data-empty": "" }, slots.empty?.()),
    h("button", { type: "button", "data-close": "", onClick: () => emit("update:open", false) }),
  ]),
});
/** A panel drawn open: its trigger (default slot), its description, its actions, its body, then its footer; or, with a `content` slot, that alone (given `close`), as the real one. Its content's class is `data-ui-content`;
 *  Escape asks `content.onEscapeKeyDown` first, then closes (`update:open`) unless that call prevented it, as the real one does. */
export const USlideover = defineComponent({
  name: "USlideover", props: ["open", "title", "description", "ui", "content"], emits: ["update:open"],
  setup: (p, { slots, emit }) => {
    const escape = (e) => { if (e.key !== "Escape") return; p.content?.onEscapeKeyDown?.(e); if (!e.defaultPrevented) emit("update:open", false); };
    const close = () => emit("update:open", false);
    return () => h("div", { "data-slideover": p.title, "data-ui-content": p.ui?.content, onKeydown: escape }, slots.content ? slots.content({ close }) : [slots.default?.(), slots.title ? h("div", { "data-title": "" }, slots.title()) : null, h("p", { "data-description": "" }, slots.description ? slots.description() : p.description), slots.actions?.(), slots.body?.(), slots.footer?.()]);
  },
});
