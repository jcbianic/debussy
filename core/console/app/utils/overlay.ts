// The rule of `<UPopover>`, `<UDropdownMenu>`, `<UTooltip>`, `<UModal>` and `<USlideover>` (components/), the console's in place of Nuxt UI's: one of Nuxt UI's is a dozen
// components even closed, a board has forty, and its reader opens one. What opens it, its trigger, is drawn alone, as Reka draws the trigger of a closed one; the overlay is
// made when it is wanted, then kept. The trigger stays the same element: a press, the focus and a screen reader's place outlive the making.
import { capitalize, cloneVNode, Comment, defineComponent, Fragment, h, mergeProps, nextTick, shallowRef, type ComponentPublicInstance, type FunctionalComponent, type PropType, type VNode } from "vue";

type Attrs = Record<string, unknown>;

/** Whether the page sets one of these, as `open` or as `:open="true"`. */
const has = (attrs: Attrs, ...names: string[]) => names.some((name) => attrs[name] === true || attrs[name] === "");

const PRESSED = { type: "button", "aria-expanded": false, "data-state": "closed" }, HOVERED = { "data-state": "closed", "data-grace-area-trigger": "" };
const NEAR = ["pointerenter", "focus"];

/** Each kind of overlay: the events of its trigger that say it is wanted, and what Reka gives the trigger of a closed one. */
const KINDS = {
  popover: { wakes: [...NEAR, "click"], closed: ({ mode }) => (mode === "hover" ? HOVERED : { ...PRESSED, "aria-haspopup": "dialog" }) },
  menu: { wakes: [...NEAR, "click"], closed: (attrs) => ({ ...PRESSED, "aria-haspopup": "menu", ...(has(attrs, "disabled") && { disabled: true, "data-disabled": "" }) }) },
  tooltip: { wakes: NEAR, closed: () => HOVERED },
  dialog: { wakes: ["click"], closed: () => ({ ...PRESSED, "aria-haspopup": "dialog" }) },
} satisfies Record<string, { wakes: string[]; closed: (attrs: Attrs) => Attrs }>;

/** Stands for the trigger in the overlay it is lent to: draws nothing (an empty list, which Vue can move; it cannot move a fragment without any), and hands over all that Reka gives a trigger. */
const Lent = defineComponent({
  inheritAttrs: false,
  props: { take: { type: Function as PropType<(given: Attrs) => void>, required: true } },
  setup: (props, { attrs }) => () => { props.take({ ...attrs }); return h(Fragment, []); },
});

function firstOf(nodes: VNode[]): VNode | undefined {
  for (const node of nodes) {
    const one = node.type === Fragment ? firstOf(node.children as VNode[]) : node.type === Comment ? undefined : node;
    if (one) return one;
  }
}

/** `full`, an overlay of Nuxt UI, made once the page opens it or its trigger hears an event that wants it, which Reka then hears too: the press that makes it opens it.
 * A disabled one is not made. */
export function whenWanted<T>(full: T, kind: keyof typeof KINDS): T {
  const { wakes, closed } = KINDS[kind];
  return defineComponent({
    name: "WhenWanted",
    inheritAttrs: false,
    setup(_, { attrs, slots }) {
      const woken = shallowRef(false);
      const given = shallowRef<Attrs>();
      let made = false;
      let trigger: VNode | undefined;
      const wake = async (e: Event) => {
        if (has(attrs, "disabled")) return;
        woken.value = true;
        await nextTick();
        for (const hear of [given.value?.[`on${capitalize(e.type)}`]].flat()) (hear as ((e: Event) => void) | undefined)?.(e);
      };
      const asleep = Object.fromEntries(wakes.map((name) => [`on${capitalize(name)}`, wake]));
      /* A component of its own: what Reka gives the trigger draws the trigger again, never the overlay that gives it. */
      const Trigger: FunctionalComponent = (_props, { slots }) => {
        const one = firstOf(slots.default!({ open: !!given.value && given.value["data-state"] !== "closed" }));
        if (!one) return;
        const { ref: _ref, ...own } = one.props ?? {};   // the vnode keeps the page's `ref` itself
        return (trigger = cloneVNode({ ...one, props: {} } as VNode, mergeProps(given.value ?? { class: attrs.class, ...closed(attrs), ...asleep }, own)));
      };
      const take = (now: Attrs) => { given.value = now; };
      /* Reka takes for a component's element the first one between the two ends of its fragment: the trigger is put between those of what stands for it. */
      const around = (it: ComponentPublicInstance | Element | null) => { if (it) (trigger?.el as ChildNode | null | undefined)?.before((it as ComponentPublicInstance).$el); };
      const lent = () => h(Lent, { take, ref: around });
      return () => {
        made ||= woken.value || has(attrs, "open", "defaultOpen", "default-open");
        const overlay = made ? h(full as never, { ...attrs }, slots.default ? { ...slots, default: lent } : slots) : null;
        return slots.default ? [h(Trigger, null, { default: slots.default }), overlay] : overlay;
      };
    },
  }) as T;
}
