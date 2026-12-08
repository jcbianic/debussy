// Named `track…`, not `use…`: it is called by a presenter (a `useCard…` call is a brick's composable, which a presenter does not make), and it
// only listens on `document`, as base/Viewer.vue does.
// What the Director selected in a card's text, brought back to the units it touches: `picked`, the first and last lines of the units whose visible
// text the selection takes, and where to put the button that comments them (`x`, `y`, in the root's own box), and the words taken (`excerpt`: what each unit gives, a line apart). Nothing is picked when the selection
// is empty, leaves the root's table (head, rail) or holds no text of any unit (a thread inserted between units is no unit's).
// Every listener is on `document`, and that is the one exception to « none on `window` » of the text's gestures: `selectionchange` exists nowhere else
// (the keyboard and the touch screen change the selection with no pointer). They are removed with the component.
// A mouse press on the table hides the button and recomputes nothing until the button is up (the selection is on its way); the lock is the mouse's
// alone, and `pointercancel` lifts it, or a long touch press, which the browser takes for its own gesture, would leave it locked. Escape clears the selection.
import type { Ref } from "vue";

export type CardPick = { line: number; end_line: number; x: number; y: number; excerpt: string };

const MARGIN = 60;   // the button is centred on x: this far from each side of the root at least
const ELEMENT = (n: Node | null) => (n && n.nodeType === 1 ? (n as Element) : n?.parentElement ?? null);

export function trackCardTextSelection(root: Ref<HTMLElement | null>, enabled: Ref<boolean>) {
  const picked = ref<CardPick | null>(null);
  let pressing = false;

  /** The visible text the selection takes in a unit (empty when it takes none: a triple-click spills to offset 0 of the next one, which is not taken). */
  const taken = (range: Range, unit: Element) => {
    const cell = unit.querySelector(".source__cell") ?? unit;   // the gutter's number is no text of the unit's
    if (!range.intersectsNode(cell)) return "";
    const inside = document.createRange();
    inside.selectNodeContents(cell);
    if (range.compareBoundaryPoints(Range.START_TO_START, inside) > 0) inside.setStart(range.startContainer, range.startOffset);
    if (range.compareBoundaryPoints(Range.END_TO_END, inside) < 0) inside.setEnd(range.endContainer, range.endOffset);
    return inside.toString().trim();
  };

  function read(): CardPick | null {
    const el = root.value;
    const selection = document.getSelection();
    if (!el || !selection || !selection.rangeCount || selection.isCollapsed) return null;
    const range = selection.getRangeAt(0);
    const table = el.querySelector(".source__table");
    if (!table || !table.contains(ELEMENT(range.commonAncestorContainer))) return null;
    const touched = [...table.querySelectorAll("[data-from]")].map((unit) => ({ unit, text: taken(range, unit) })).filter((t) => t.text !== "");
    if (!touched.length) return null;
    const rects = [...range.getClientRects()].filter((r) => r.width);
    const rect = rects[rects.length - 1] ?? range.getBoundingClientRect();
    const box = el.getBoundingClientRect();
    const x = Math.max(MARGIN, Math.min(rect.right - box.left, box.width - MARGIN));
    return { line: Number(touched[0]!.unit.getAttribute("data-from")), end_line: Number(touched[touched.length - 1]!.unit.getAttribute("data-to")), x, y: rect.bottom - box.top + 6, excerpt: touched.map((t) => t.text).join("\n") };
  }

  function update() {
    picked.value = enabled.value && !pressing ? read() : null;
  }
  const clear = () => { picked.value = null; };
  const pressed = (e: Event) => {
    const target = ELEMENT(e.target as Node | null);
    if ((e as PointerEvent).pointerType !== "mouse" || !target || !root.value?.contains(target) || target.closest("[data-ask], .source__inset, .source__judge")) return;
    pressing = true;
    clear();
  };
  const released = () => { if (!pressing) return; pressing = false; update(); };
  const cancelled = () => { pressing = false; update(); };
  const key = (e: KeyboardEvent) => {
    if (e.key !== "Escape" || !picked.value) return;
    document.getSelection()?.removeAllRanges();
    clear();
  };

  watch(enabled, update);
  onMounted(() => {
    document.addEventListener("selectionchange", update);
    document.addEventListener("pointerdown", pressed);
    document.addEventListener("pointerup", released);
    document.addEventListener("pointercancel", cancelled);
    document.addEventListener("keydown", key);
  });
  onBeforeUnmount(() => {
    document.removeEventListener("selectionchange", update);
    document.removeEventListener("pointerdown", pressed);
    document.removeEventListener("pointerup", released);
    document.removeEventListener("pointercancel", cancelled);
    document.removeEventListener("keydown", key);
  });
  return { picked, clear };
}
