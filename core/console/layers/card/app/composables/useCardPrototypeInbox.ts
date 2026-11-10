// What the prototypes' frames say to the page. A frame is sandboxed without an origin: its messages come from the origin "null", as every
// such frame's do, so the origin proves nothing; the sender is. Only a window that is the frame of a registered prototype is heard, its
// message is read by `cardPrototypeMessage` (what is not one is ignored), and one is handled at a time: a prototype that floods the page
// is heard once, until that one is done.
export function useCardPrototypeInbox(handle: (message: CardPrototypeMessage) => Promise<unknown>) {
  const frames = new Set<HTMLIFrameElement>();
  let busy = false;
  /** A prototype's frame is drawn (`mounted`) or taken off the page. */
  const frame = (el: HTMLIFrameElement, mounted: boolean) => { if (mounted) frames.add(el); else frames.delete(el); };
  async function heard(e: MessageEvent) {
    if (busy || e.origin !== "null" || !e.source || ![...frames].some((f) => f.contentWindow === e.source)) return;
    const message = cardPrototypeMessage(e.data);
    if (!message) return;
    busy = true;
    try { await handle(message); } finally { busy = false; }
  }
  onMounted(() => window.addEventListener("message", heard));
  onBeforeUnmount(() => window.removeEventListener("message", heard));
  return { frame };
}
