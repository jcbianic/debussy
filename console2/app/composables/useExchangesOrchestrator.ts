// L'orchestrateur de l'onglet Échanges : les gestes du Director sur le fil d'une carte orchestrée. Une option d'une question ouverte (commande `answer`),
// Valider / Refuser une demande de validation (le verdict de la barre du bas), un message libre (`message`, ou `answer` quand une question de conception est ouverte).
// Tous s'écrivent dans le journal de la carte ; l'orchestrateur les lit à sa prochaine reprise. Les verdicts Go / Ajuster / Rejeter restent ceux de la barre du bas.
// Les règles d'affichage sont dans utils/exchangesView (pur, testé) ; le présentateur (components/card/ExchangesView.vue) n'a ni passerelle ni toast.
import type { ExchangeAskView } from "@contract";
import { useCardConversation } from "~/composables/card-detail/slices";
import type { Card, CardDetail } from "~/data/types";
import type { ExchangeRow } from "~/utils/exchanges";
import { presentExchanges } from "~/utils/exchangesView";

export function useExchangesOrchestrator(card: () => Card, detail: () => CardDetail, rows: () => ExchangeRow[]) {
  const { gw, verdict } = useConsole();
  const cd = useCardConversation(card().task);
  const toast = useToast();
  const E = L.card.exchanges;

  const sending = computed(() => gw.sending(card().task));
  const canVerdict = computed(() => gw.can("verdict") && !sending.value);
  const vm = computed(() => presentExchanges({
    x: detail().core?.exchanges, rows: rows(), can: { answer: cd.can.value.answer, message: cd.can.value.message }, closed: cd.closed.value, canVerdict: canVerdict.value, sending: cd.isSending,
  }));

  const sentToast = (description?: string) => toast.add({ title: E.sent, description: description ? `${description} · ${E.sentWhy}` : E.sentWhy, color: "success", icon: "i-lucide-send", duration: 5000 });
  const failToast = (message: string) => toast.add({ title: E.notSent, description: message, color: "error", icon: "i-lucide-circle-alert" });

  async function pick(a: ExchangeAskView, row: ExchangeRow, o: { id: string; label: string }) {
    if (!vm.value.canPick(a, row)) return;
    const r = await cd.answer(a.id, { optionId: o.id });
    if (!r.ok) failToast(r.message);
    else sentToast(o.label);
  }

  // Une demande de validation : Valider est le verdict `validate` de la barre du bas ; Refuser est `adjust`, qui demande sa note.
  const refusing = ref<string | null>(null);
  const refuseNote = ref("");
  async function validate() {
    if (!canVerdict.value) return;
    const r = await verdict(card().task, "validate");
    if (!r.ok) toast.add({ title: E.notSent, description: r.error.message, color: "error", icon: "i-lucide-circle-alert" });
    else toast.add({ title: E.validated, description: E.sentWhy, color: "success", icon: "i-lucide-check", duration: 5000 });
  }
  async function refuse() {
    const note = refuseNote.value.trim();
    if (!canVerdict.value || !note) return;
    const r = await verdict(card().task, "adjust", note);
    if (!r.ok) { toast.add({ title: E.notSent, description: r.error.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
    refusing.value = null;
    refuseNote.value = "";
    toast.add({ title: E.refused, description: E.sentWhy, color: "success", icon: "i-lucide-check", duration: 5000 });
  }

  // Le message libre : la commande `message`, une ligne de texte seul du journal ; une question de conception ouverte reçoit plutôt une réponse (`answer`, qui la ferme).
  const reply = ref("");
  async function sendReply() {
    const t = reply.value.trim();
    const v = vm.value;
    if (!t || !v.canReply || v.replySending) return;
    const r = await (v.design ? cd.answer(v.design.id, { text: t }) : cd.sendMessage(t));
    if (!r.ok) { failToast(r.message); return; }
    reply.value = "";
    sentToast();
  }
  return { vm, reply, refusing, refuseNote, pick, validate, refuse, sendReply };
}
