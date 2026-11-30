// What the prototypes' frames propose to the page. A frame is sandboxed without an origin: its messages come from the origin "null", as every
// such frame's do, so the origin proves nothing; the sender is. Only a window that is the frame of a registered prototype is heard, and its
// message is read by `cardPrototypeMessage` (what is not one is ignored). A message writes nothing: it is the one proposal the page puts to
// the Director (the last replaces the one before), and a person alone sends it or drops it. A script that speaks on its own is no one's gesture.
// The proposal is kept in `sessionStorage` per card, so that it outlives the page of the card and the page of the artifact it was made on (the
// frame is read again at each, and says nothing more); what is read back goes through `cardPrototypeMessage` again. A browser that keeps nothing: it lives as long as the page.
import { cardPrototypeMessage, type CardPrototypeMessage } from "../utils/cardPrototype";
import { cardProposalStore } from "../utils/cardDrafts";

export function useCardPrototypeInbox(card: () => string) {
  const frames = new Set<HTMLIFrameElement>();
  const proposal = ref<CardPrototypeMessage | null>(null);
  /** A prototype's frame is drawn (`mounted`) or taken off the page. */
  const frame = (el: HTMLIFrameElement, mounted: boolean) => { if (mounted) frames.add(el); else frames.delete(el); };
  function heard(e: MessageEvent) {
    if (e.origin !== "null" || !e.source || ![...frames].some((f) => f.contentWindow === e.source)) return;
    const message = cardPrototypeMessage(e.data);
    if (message) proposal.value = message;
  }
  const load = () => {
    try { const raw = globalThis.sessionStorage?.getItem(cardProposalStore(card())); proposal.value = raw ? cardPrototypeMessage(JSON.parse(raw)) : null; } catch { proposal.value = null; }
  };
  const keep = () => {
    try {
      if (proposal.value) globalThis.sessionStorage?.setItem(cardProposalStore(card()), JSON.stringify(proposal.value));
      else globalThis.sessionStorage?.removeItem(cardProposalStore(card()));
    } catch { /* the proposal lives as long as the page */ }
  };
  watch(card, load);
  watch(proposal, keep, { flush: "sync" });
  onMounted(load);
  onMounted(() => window.addEventListener("message", heard));
  onBeforeUnmount(() => window.removeEventListener("message", heard));
  return { frame, proposal, drop: () => { proposal.value = null; } };
}
