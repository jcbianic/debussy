import { onBeforeUnmount, ref, watch, type Ref } from "vue";

// The width of an element, rounded, as long as it is there: 0 until it is measured.
export function useWidth(el: Ref<HTMLElement | null>) {
  const width = ref(0);
  let sizer: ResizeObserver | undefined;
  watch(el, (e) => {
    sizer?.disconnect();
    if (!e) return;
    sizer = new ResizeObserver(([entry]) => { if (entry) width.value = Math.round(entry.contentRect.width); });
    sizer.observe(e);
  }, { flush: "post" });
  onBeforeUnmount(() => sizer?.disconnect());
  return width;
}
