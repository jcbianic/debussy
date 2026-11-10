// What the prototypes' frames propose to the page. A frame is sandboxed without an origin: its messages come from the origin "null", as every
// such frame's do, so the origin proves nothing; the sender is. Only a window that is the frame of a registered prototype is heard, and its
// message is read by `cardPrototypeMessage` (what is not one is ignored). A message writes nothing: it is the one proposal the page puts to
// the Director (the last replaces the one before), and a person alone sends it or drops it. A script that speaks on its own is no one's gesture.
export function useCardPrototypeInbox() {
  const frames = new Set<HTMLIFrameElement>();
  const proposal = ref<CardPrototypeMessage | null>(null);
  /** A prototype's frame is drawn (`mounted`) or taken off the page. */
  const frame = (el: HTMLIFrameElement, mounted: boolean) => { if (mounted) frames.add(el); else frames.delete(el); };
  function heard(e: MessageEvent) {
    if (e.origin !== "null" || !e.source || ![...frames].some((f) => f.contentWindow === e.source)) return;
    const message = cardPrototypeMessage(e.data);
    if (message) proposal.value = message;
  }
  onMounted(() => window.addEventListener("message", heard));
  onBeforeUnmount(() => window.removeEventListener("message", heard));
  return { frame, proposal, drop: () => { proposal.value = null; } };
}
