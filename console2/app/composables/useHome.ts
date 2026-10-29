import { homeSessions, lastDelivered, waitingFor, waitKeys } from "~/utils/home";
import { incidentGroups, healthOf } from "~/utils/homeHealth";
import { resumeOf } from "~/utils/homeMemory";

// L'Accueil assemblé : ce qui attend l'humain dans le contexte choisi, puis ce qui tourne, la santé de la boucle et la reprise.
// Sur un vrai cœur, un bloc dont la donnée n'existe pas reste vide (sessions, stats, incidents) ; la page le masque.
export function useHome() {
  const { gw, snap, cards, context, contexts, contextInfo, sessions: demoSessions, incidents, agentsOn, contextAgents, waitingYou, instance } = useConsole();
  const nowMs = useState("now", () => Date.now());
  const core = useSessions();
  const { last, fresh } = useHomeMemory(() => waitKeys(cards.value));

  const waiting = computed(() => waitingFor(cards.value, context.value, nowMs.value));
  const sessions = computed(() => homeSessions(gw.live.value && gw.has("sessions") ? core.list.value ?? [] : null, demoSessions.value, cards.value, context.value, nowMs.value));
  const health = computed(() => healthOf(snap.value?.stats));
  const groups = computed(() => incidentGroups(incidents.value, cards.value));
  const resume = computed(() => resumeOf(last.value, cards.value, context.value, nowMs.value));
  const lastDone = computed(() => lastDelivered(cards.value, context.value));
  const contextLabel = computed(() => contextInfo.value?.label ?? "Tous");
  // Seul le contexte est en pause (l'instance, elle, a son bandeau dans la mise en page).
  const contextPaused = computed(() => context.value !== "all" && gw.has("agents-switch") && agentsOn.value && contextAgents(context.value).ownOff);
  const elsewhere = computed(() => ({ n: waiting.value.elsewhere.n, labels: waiting.value.elsewhere.contexts.map((id) => contexts.value.find((c) => c.id === id)?.label ?? id) }));
  const hasContexts = computed(() => contexts.value.length > 1);
  const showAll = () => { context.value = "all"; };
  return { instance, waiting, fresh, elsewhere, waitingYou, sessions, health, groups, resume, lastDone, contextLabel, hasContexts, contextPaused, canRetry: computed(() => gw.can("retry")), hasSessions: computed(() => gw.has("sessions")), showAll };
}
