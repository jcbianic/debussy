// How the reader comes to a link, said before he follows it: he reaches it (the pointer, the focus, a finger), rests on it, presses it. One listener for the document, whatever draws
// the links; and what is asked of its page meanwhile (`askedAhead`). Tested by `pnpm test`.

/** `pressed`: he goes there in this tab, as sure as can be before the click. */
export type Pointed = "reached" | "rested" | "pressed";

/** What is asked of a page before its reader is there, by how he comes to it (`gone`: he is on his way, whatever leads him): its code once he reaches its link, then what it reads once he
 * rests on it, but what is read outside the ledger, which costs a process or the network and waits until he is sure to go. `sparing`: his connection is, and nothing is asked until then. */
export function askedAhead<R extends { outside?: boolean }>(how: Pointed | "gone", sparing: boolean, reads: () => R[]): { code: boolean; reads: R[] } {
  const sure = how === "pressed" || how === "gone";
  if (!sure && sparing) return { code: false, reads: [] };
  if (how === "reached") return { code: true, reads: [] };
  return { code: false, reads: reads().filter((read) => sure || !read.outside) };
}

/** Whether the reader's connection asks that nothing be fetched on a guess. */
export const sparingData = (net: { saveData?: boolean; effectiveType?: string } | undefined) => !!net?.saveData || !!net?.effectiveType?.includes("2g");

/** How long he rests on a link before it is said: a pointer that crosses a list, or a Tab held down, stops on none of its links. */
const REST_MS = 60;

const linkOf = (e: Event) => (e.target instanceof Element ? e.target.closest("a[href]") : null);

/** Tells `heard` how the reader comes to a link of `root`, each time he does, whatever he crosses in it. The returned function stops it. */
export function pointing(root: EventTarget, heard: (link: Element, how: Pointed) => void): () => void {
  let on: Element | null = null;
  let rest: ReturnType<typeof setTimeout> | undefined;
  const reach = (e: Event) => {
    const link = linkOf(e);
    if (link === on) return;   // from a part of the link to another
    clearTimeout(rest);
    on = link;
    if (!link) return;
    heard(link, "reached");
    rest = setTimeout(() => heard(link, "rested"), REST_MS);
  };
  const press = (e: Event) => {
    const link = linkOf(e), { button, metaKey, ctrlKey, shiftKey, altKey, pointerType } = e as PointerEvent;
    if (link && pointerType !== "touch" && !button && !metaKey && !ctrlKey && !shiftKey && !altKey) heard(link, "pressed");   // else a menu, another tab, a download; and a finger may only begin to scroll
  };
  const listeners = [["pointerover", reach], ["focusin", reach], ["pointerdown", press]] as const;
  for (const [type, f] of listeners) root.addEventListener(type, f, { passive: true, capture: true });
  return () => { clearTimeout(rest); for (const [type, f] of listeners) root.removeEventListener(type, f, { capture: true }); };
}
