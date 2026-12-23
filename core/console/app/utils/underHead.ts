// What docks under a page's header (a board's heads by lots, a day of a journal, a panel beside the content) sticks at the header's foot, which the page alone measures (AppPage).
// The page hands it to those blocks and writes it nowhere itself: a property every element inherits, on the page's root, would restyle the whole page at each step of the header's fold.
import { inject, shallowRef, watchEffect, type InjectionKey, type Ref } from "vue";

export const HEAD_BOTTOM: InjectionKey<Readonly<Ref<number>>> = Symbol("head-bottom");

/** The `ref` of a block that docks under the page's header: its style says where the header's foot is, once measured. Written straight there, for a block may hold a whole list
 *  that a reactive style would draw again. Until then, and out of a page, the stylesheet says it. */
export function underHead() {
  const bottom = inject(HEAD_BOTTOM, undefined);
  const block = shallowRef<HTMLElement | null>(null);
  watchEffect(() => { if (bottom?.value) block.value?.style.setProperty("--sk-head-bottom", `${bottom.value}px`); }, { flush: "post" });
  return block;
}
