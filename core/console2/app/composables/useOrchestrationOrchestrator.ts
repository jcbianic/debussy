// L'orchestrateur de l'onglet Orchestration : en démo, la conversation simulée avec l'orchestrateur (et le dock qui l'ouvre) ; sur un cœur, le fil de la tâche
// (ADR 0005) : écrire un message, demander où l'on en est, avec le toast de chaque résultat. Les règles d'affichage sont dans utils/orchestrationView (pur, testé).
import { useCardConversation } from "~/composables/card-detail/slices";
import type { Card, CardDetail } from "~/data/types";
import { presentOrchestration } from "~/utils/orchestrationView";

export function useOrchestrationOrchestrator(card: () => Card, detail: () => CardDetail) {
  const { threadFor } = useConsole();
  const dock = useChatDock();
  const cd = useCardConversation(card().task);
  const toast = useToast();

  const text = ref("");
  const err = ref("");
  const thread = computed(() => threadFor(card().task) ?? threadFor(card().session ?? ""));
  const sending = computed(() => cd.isSending("message"));
  const asking = computed(() => cd.isSending("ask"));
  const vm = computed(() => presentOrchestration({
    mode: cd.mode.value, thread: thread.value, entries: detail().thread ?? [], canMessage: cd.can.value.message, canAsk: cd.can.value.ask, closed: cd.closed.value,
    sending: sending.value, asking: asking.value, err: err.value,
  }));

  async function askPoint() {
    const r = await cd.askStatus();
    if (!r.ok) toast.add({ title: "Demande de point non envoyée", description: r.message, color: "error", icon: "i-lucide-circle-alert" });
  }
  async function submit() {
    const t = text.value.trim();
    if (!t || sending.value) return;
    err.value = "";
    const r = await cd.sendMessage(t);
    if (!r.ok) { err.value = r.message; toast.add({ title: "Message non envoyé", description: r.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
    text.value = "";
    toast.add({ title: "Message envoyé", description: "Lu à la prochaine itération de build", color: "success", icon: "i-lucide-send", duration: 4000 });
  }
  return { vm, text, askPoint, submit, openDock: (threadId: string) => dock.show(threadId) };
}
