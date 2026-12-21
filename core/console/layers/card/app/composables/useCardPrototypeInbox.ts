// A frame is sandboxed without an origin: its messages come from the origin "null", so the origin proves nothing; the sender is. Only a window that is the frame of a registered prototype is heard, and a message writes nothing: it is the one proposal the page puts to the Director, and a person alone sends it or drops it.
// The proposal is kept in `sessionStorage` per card, so that it outlives the page of the card and the page of the artifact it was made on; what is read back goes through `cardPrototypeMessage` again.
import { cardPrototypeMessage, type CardPrototypeMessage } from "../utils/cardPrototype";
import { cardProposalStore } from "../utils/cardDrafts";

export function useCardPrototypeInbox(card: () => string) {
  const frames = new Set<HTMLIFrameElement>();
  const proposal = ref<CardPrototypeMessage | null>(null);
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
