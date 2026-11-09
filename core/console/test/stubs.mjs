// The components from outside the console (Nuxt, Nuxt UI), reduced to the element they draw: a presenter's test checks the presenter,
// not them. A presenter that uses one missing here fails to import, naming it: add it.
import { defineComponent, h } from "vue";

const element = (name, tag, props, attrs) => defineComponent({
  name, props, emits: ["update:modelValue"],
  setup: (p, { slots, emit }) => () => h(tag, attrs(p, emit), slots.default?.()),
});
const field = (emit) => (e) => emit("update:modelValue", e.target.value);

export const NuxtLink = element("NuxtLink", "a", ["to"], (p) => ({ href: p.to }));
export const UIcon = element("UIcon", "span", ["name"], (p) => ({ "data-icon": p.name }));
export const UInput = element("UInput", "input", ["modelValue"], (p, emit) => ({ value: p.modelValue, onInput: field(emit) }));
export const UTextarea = element("UTextarea", "textarea", ["modelValue"], (p, emit) => ({ value: p.modelValue, onInput: field(emit) }));
export const UButton = defineComponent({
  name: "UButton", props: ["label", "icon", "loading", "disabled", "type", "to"],
  setup: (p, { slots }) => () => p.to
    ? h("a", { href: p.to }, [p.label, slots.default?.()])
    : h("button", { type: p.type ?? "button", disabled: p.disabled || p.loading }, [p.label, slots.default?.()]),
});
export const UTooltip = element("UTooltip", "span", ["text", "content", "disabled", "kbds"], () => ({}));
export const UFormField = element("UFormField", "label", ["label"], (p) => ({ "data-label": p.label }));
export const UAlert = element("UAlert", "p", ["title"], (p) => ({ role: "alert", textContent: p.title }));
/** A popover drawn open: its trigger (default slot) then its content. */
export const UPopover = defineComponent({
  name: "UPopover", props: ["open", "content"], emits: ["update:open"],
  setup: (_, { slots }) => () => h("div", { "data-popover": "" }, [slots.default?.(), slots.content?.()]),
});
/** A dialog drawn open: its trigger (default slot) then its body. */
export const UModal = defineComponent({
  name: "UModal", props: ["open", "title"],
  setup: (p, { slots }) => () => h("div", { "data-modal": p.title }, [slots.default?.(), slots.body?.()]),
});
/** A panel drawn open: its trigger (default slot), its description, its actions, then its body. */
export const USlideover = defineComponent({
  name: "USlideover", props: ["open", "title", "description", "ui"],
  setup: (p, { slots }) => () => h("div", { "data-slideover": p.title }, [slots.default?.(), h("p", { "data-description": "" }, p.description), slots.actions?.(), slots.body?.()]),
});
