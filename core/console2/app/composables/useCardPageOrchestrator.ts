// L'orchestrateur de la page d'une carte (pages/board/tasks/[id].vue) : tout ce qu'elle lit (détail, capacités, route) et décide (onglets, étape en
// avant, fermeture), sans toucher au DOM. Les règles vivent dans utils/ (cardTabs, cardTabMarks), testées sans Vue ; le défilement et les
// observateurs sont dans useCardPageChrome. La page n'a plus qu'à poser ces valeurs dans son gabarit.
import type { StepId } from "~/data/types";
import { openAsks } from "~/utils/exchanges";
import { defaultTabFor, designTabs, resolveTab, tabAvailable, visibleGroups, type CardTabId, type TabFacts } from "~/utils/cardTabs";
import { tabMarks } from "~/utils/cardTabMarks";
import { useCardDeliverables, useCardExchanges, useCardProto } from "~/composables/card-detail/load";

const STEP_IDS = ["framing", "awaiting-verdict", "building", "review", "delivering", "delivered"];

export type CardPageOrchestrator = ReturnType<typeof useCardPageOrchestrator>;

export function useCardPageOrchestrator() {
  const route = useRoute();
  const { card: find, closable } = useConsole();
  const { snapshot, has, can } = useCapabilities();

  const taskId = computed(() => String(route.params.id));
  const snapCard = computed(() => find(taskId.value));
  // Sans snapshot, le layout affiche l'état de liaison : « introuvable » n'a de sens que sur des données reçues.
  if (!snapCard.value && snapshot.value) throw createError({ statusCode: 404, statusMessage: L.card.notFound, fatal: true });
  useHead({ title: computed(() => `${snapCard.value?.task} · ${brandNameOf(snapshot.value)}`) });

  const cd = useCardDetail(taskId);
  const { detail, status, loadError, reload, openQuestions, siblings, totals, draftCount, mode, runningCount, artDraftCount } = cd;
  // Ce que le cœur sert avant le Go ou hors paires : le prototype, les livrables, le journal d'une carte orchestrée.
  const proto = useCardProto(taskId);
  const deliverables = useCardDeliverables(taskId);
  const exchanges = useCardExchanges(taskId);
  // La conception (hors des lignes d'Échanges) : son onglet, son nombre, son point, et le point d'Échanges sans l'attente de la seule conception.
  const design = computed(() => designTabs(detail.value.core?.exchanges, taskId.value));

  // Le délai de livraison d'une carte livrée : celui du snapshot, sinon celui du détail du cœur.
  const card = computed(() => {
    const c = snapCard.value;
    const m = detail.value.core?.deliveryMin;
    return c && c.deliveryMin === undefined && m !== undefined ? { ...c, deliveryMin: Math.max(1, Math.round(m)) } : c;
  });
  // La file de tests : une ligne sous l'en-tête, relue à l'heure courante de la console.
  const nowMs = useState<number>("now", () => Date.now());
  const queueLine = computed(() => (card.value?.testQueue ? testQueueLine(card.value.testQueue, nowMs.value) : undefined));

  // Fermer la carte : le cœur interrompt ce qui tourne pour elle ; la fiche passe à « Fermé » au snapshot suivant.
  const { closing, error: closeError, closeCard } = useCloseCard();
  const stoppedNow = computed(() => !!card.value && cardDeliveryStatus(card.value, detail.value.core?.delivery).kind === "stopped");
  // Arrêtée ou bloquée, la barre Verdict porte déjà « Fermer » : la ligne du bas n'est plus l'emplacement.
  const barClose = computed(() => !!card.value && (!!card.value.blocked || stoppedNow.value));
  const showClose = computed(() => !!card.value && closable(card.value) && !barClose.value);

  // Étape mise en avant : partagée entre la bande, le résumé, le graphe et le journal. ?etape= sert aux liens de démo.
  const fromQuery = String(route.query.etape ?? "");
  const focus = ref<StepId | null>(STEP_IDS.includes(fromQuery) ? (fromQuery as StepId) : null);
  watch(taskId, () => (focus.value = null));
  // L'Accueil propose de reprendre la dernière fiche ouverte.
  watch(taskId, (id) => rememberCard(id), { immediate: true });

  // Les onglets : ce qui existe (utils/cardTabs, selon ce que la démo ou le cœur sert), leur rang, l'actif (?vue=).
  const tabFacts = computed<TabFacts>(() => {
    const d = detail.value;
    return {
      mode: mode.value, has: (f) => has(f as Parameters<typeof has>[0]), can: { message: cd.can.value.message, ask: can("ask") },
      exchanges: !!d.core?.exchanges, design: design.value.present,
      pistes: !!d.pistes, questions: d.questions.length, diff: !!d.diff, metrics: !!d.metrics, postmortem: !!d.core?.postmortem, delivery: !!d.core?.delivery,
      runs: d.runs.length, thread: d.thread !== undefined, journal: d.journal.length, coreJournal: !!d.core?.journal, graphNodes: d.graph.nodes.length,
      proto: proto.value.length, deliverables: deliverables.value.length,
    };
  });
  const groups = computed(() => visibleGroups((id) => tabAvailable(id, tabFacts.value)));
  const tabs = computed(() => groups.value.flatMap((g) => g.tabs));
  const tabIds = computed(() => tabs.value.map((t) => t.id));
  // Sur un vrai cœur, « Orchestration » devient le fil de la tâche : le moteur est un orchestrateur, pas un agent à qui parler en direct.
  const labelOf = (t: { id: CardTabId; label: string }) => (t.id === "orchestration" && mode.value.taskThreadLabel ? L.card.tabs.thread : t.label);
  // Ce qui manque vraiment, dit en une ligne sous le rail.
  const MISSING: [Parameters<typeof has>[0], string][] = [["card-diff", L.card.missing.diff], ["card-visual", L.card.missing.visual], ["card-metrics", L.card.missing.metrics], ["card-pistes", L.card.missing.pistes], ["card-questions", L.card.missing.questions], ["card-postmortem", L.card.missing.postmortem], ["card-comments", L.card.missing.comments], ["card-thread", L.card.missing.thread], ["card-usage", L.card.missing.usage]];
  const missing = computed(() => MISSING.filter(([f]) => !has(f)).map(([, label]) => label));

  const keys = computed(() => detail.value.proofs?.keys ?? detail.value.visual?.keys ?? []);
  const runs = computed(() => detail.value.runs ?? []);
  // Tant qu'une question de conception ou une question ordinaire est ouverte, c'est elle que le Director vient trancher : son onglet passe en premier.
  const mainTab = (step: string): CardTabId => defaultTabFor(step, tabIds.value, {
    stopped: stoppedNow.value && step === card.value?.step, design: design.value.open, questions: openQuestions.value.length > 0,
    proofs: keys.value.length > 0 ? "ecrans" : runs.value.length > 0 ? "tests" : undefined,
  });
  const defaultTab = computed(() => mainTab(focus.value ?? card.value!.step));
  const tab = computed(() => resolveTab(String(route.query.vue ?? ""), tabIds.value, defaultTab.value));
  // Va sur un onglet (?vue=) ; faux si cette carte n'a pas cet onglet.
  function setTab(id: string): boolean {
    if (!tabIds.value.some((t) => t === id)) return false;
    if (route.query.vue !== id) navigateTo({ path: route.path, query: { ...route.query, vue: id } }, { replace: true });
    return true;
  }
  const nodeCount = computed(() => detail.value.graph.nodes.filter((n) => n.state !== "planned").reduce((t, n) => t + (n.members?.length ?? 1), 0));
  const marks = computed(() => tabMarks({
    detail: detail.value, openQuestions: openQuestions.value.length, openAsks: openAsks(exchanges.value).length, proto: proto.value.length, deliverables: deliverables.value.length,
    nodeCount: nodeCount.value, runningCount: runningCount.value, drafts: draftCount.value + artDraftCount.value, design: design.value,
  }));
  // Observabilité est repliée ; un clic l'ouvre pour la visite de cette carte (l'onglet actif qui y est l'ouvre aussi, sans rien retenir).
  const manualObs = ref(false);
  watch(taskId, () => (manualObs.value = false));
  // PROTOTYPE JETABLE 2026-11-03-d3 : la variante du Journal (?variant=A|B|C), absente hors prototype.
  const protoVariant = computed(() => { const v = String(route.query.variant ?? ""); return ["A", "B", "C"].includes(v) ? v : ""; });

  return {
    card, detail, siblings, totals, status, loadError, reload, queueLine,
    closing, closeError, closeCard, showClose,
    focus, groups, tabs, tab, setTab, mainTab, labelOf, missing, marks, manualObs,
    proto, deliverables, exchanges, protoVariant, hasCard: computed(() => !!card.value),
  };
}
