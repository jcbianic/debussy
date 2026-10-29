import { cloud as cloudCfg } from "~/data/mock";
import { history, HISTORY_DAYS, HIST_NOW_MIN, HIST_TODAY } from "~/data/history";
import type { Session } from "~/data/types";
import { OTHERS, NO_TASK, periods } from "~/utils/consumption";
import { applyCeiling, attentionItems, capGroup, moveSession, nudgeSession, pauseGroup, pauseSession, raiseLimit, resumeSession, stopSession } from "~/utils/control";
import { withChange, type LeverChange, type Recommendation } from "~/utils/recommendations";
import { slotCeiling } from "~/utils/liveControl";
import { ACTIVITIES, ACTIVITY_LABEL, defaultLevers, type GroupBy, type Levers, type Strategy } from "~/utils/vocab";

const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v));

// L'état et les actions du panneau de contrôle. Les leviers sont la source unique des pages Réglages (quota, machine, instance) ;
// toutes les actions sont des commandes simulées côté console, annulables par toast, tant que le cœur ne les porte pas.
export function useControl() {
  const c = useConsole();
  const toast = useToast();
  const groupBy = useCookie<GroupBy>("debussy-group-by", { default: () => "activity", maxAge: 60 * 60 * 24 * 365 });
  const levers = useState<Levers>("levers", () => defaultLevers(c.instance.quota.maxRunning));
  // Même clé que useConsole : la liste locale des sessions simulées (celle que les actions modifient).
  const store = useState<Session[]>("sessions");

  // Applique un changement, le dit par un toast, et le rend annulable : l'ancien état (leviers et sessions) revient d'un clic.
  function commit(title: string, description: string, mutate: () => void) {
    const before = { levers: clone(levers.value), sessions: clone(store.value) };
    mutate();
    toast.add({
      title, description, icon: "i-lucide-check", color: "success",
      actions: [{ label: "Annuler", color: "neutral", variant: "outline", onClick: () => { levers.value = before.levers; store.value = before.sessions; toast.add({ title: "Annulé", icon: "i-lucide-undo-2" }); } }],
    });
  }

  const max = () => levers.value.maxRunning;
  const label = (id: string) => store.value.find((s) => s.id === id)?.id ?? id;

  // `silent` : depuis une page Réglages, où « Enregistrer » est déjà le geste explicite (pas de toast d'annulation).
  function setMaxRunning(n: number, silent = false) {
    const from = max();
    if (n === from) return;
    const apply = () => { levers.value.maxRunning = n; store.value = applyCeiling(store.value, n); };
    if (silent) return apply();
    commit(`Plafond de sessions : ${from} → ${n}`, "Réglage simulé, aussi visible dans Réglages > Machine.", apply);
  }
  function setStrategy(v: Strategy) {
    commit("Stratégie de quota changée", `${v === "linear" ? "Étaler" : v === "early" ? "Consommer tôt" : "Garder une réserve"} (simulé).`, () => { levers.value.strategy = v; });
  }
  function setReserve(n: number) {
    if (n === levers.value.reserve) return;
    commit(`Réserve auto-amélioration : ${n} %`, "Réglage simulé, aussi visible dans Réglages > Quota.", () => { levers.value.reserve = n; });
  }
  // Leviers par activité (modèle, placement, tours max) et recommandations : même chemin, même annulation.
  function setLever(change: LeverChange) {
    if (change.lever === "maxRunning") return setMaxRunning(change.value);
    const what = change.lever === "model" ? "Modèle par défaut" : change.lever === "placement" ? "Placement par défaut" : "Tours max";
    commit(`${what} : ${ACTIVITY_LABEL[change.activity]} → ${change.value}`, "S'applique aux prochaines sessions (simulé).", () => { levers.value = withChange(levers.value, change); });
  }
  const applyRecommendation = (r: Recommendation) => setLever(r.change);

  // Actions sur les sessions.
  const act = (title: string, desc: string, fn: (s: Session[]) => Session[]) => commit(title, desc, () => { store.value = fn(store.value); });
  const pause = (id: string) => act(`${label(id)} en pause`, "Le slot est libéré.", (s) => pauseSession(s, id, max()));
  const resume = (id: string) => act(`${label(id)} reprise`, "Elle attend un slot si la machine est pleine.", (s) => resumeSession(s, id, max()));
  const stop = (id: string) => act(`${label(id)} arrêtée`, "Action simulée.", (s) => stopSession(s, id, max()));
  const runOnCloud = (id: string) => act(`${label(id)} lancée sur le cloud`, "Elle ne passe plus par la file de la machine.", (s) => moveSession(s, id, "cloud", max()));
  const repatriate = (id: string) => act(`${label(id)} rapatriée sur la machine`, "Elle attend un slot si la machine est pleine.", (s) => moveSession(s, id, "local", max()));
  const nudge = (id: string) => act(`${label(id)} relancée`, "Action simulée.", (s) => nudgeSession(s, id));
  const raise = (id: string, kind: "budget" | "turns") => act(`${kind === "budget" ? "Budget" : "Tours"} de ${label(id)} relevé de 50 %`, "Action simulée.", (s) => raiseLimit(s, id, kind));
  const groupName = (by: GroupBy, key: string) => labelOf(by, key);
  const pauseOf = (by: GroupBy, key: string) => act(`${groupName(by, key)} en pause`, "Ses sessions actives et en file sont en pause.", (s) => pauseGroup(s, by, key, max()));
  const capOf = (by: GroupBy, key: string, n: number) => act(`${groupName(by, key)} plafonné à ${n}`, "Le surplus passe en file (raison : plafond du groupe).", (s) => capGroup(s, by, key, n));

  // Libellés et couleurs des groupes, selon la dimension de regroupement. Les couleurs sont stables (ordre canonique).
  function labelOf(by: GroupBy, key: string): string {
    if (key === OTHERS) return "Autres";
    if (key === NO_TASK) return "Hors tâche";
    if (by === "context") return c.contexts.value.find((x) => x.id === key)?.label ?? key;
    if (by === "activity") return ACTIVITY_LABEL[key as keyof typeof ACTIVITY_LABEL] ?? key;
    return key;
  }
  function colorOf(by: GroupBy, key: string, rank = 0): string {
    if (key === OTHERS || key === NO_TASK) return "var(--sk-line2)";
    const i = by === "activity" ? ACTIVITIES.indexOf(key as (typeof ACTIVITIES)[number]) : by === "context" ? Math.max(0, c.contexts.value.findIndex((x) => x.id === key)) : rank;
    return `var(--ch-${(i % 6) + 1})`;
  }

  // Données de la capacité : la machine et le cloud servent tous les contextes, ce bloc ne suit donc pas le filtre de contexte.
  const all = c.sessions;
  const cloudSpent = computed(() => all.value.filter((s) => s.where === "cloud" && s.startedMin <= HIST_NOW_MIN).reduce((a, s) => a + s.cost, 0));
  const attention = computed(() => attentionItems(c.vSessions.value, c.incidents.value));

  // Onglet Historique : la période (7, 30 ou 90 j) et ses données, partagées par toutes les cartes. L'historique est celui du
  // compte, pas d'un contexte : il ne suit pas le filtre de contexte (le quota et le cloud sont communs).
  const period = useState<number>("hist-period", () => 30);
  const p = computed(() => periods(history, period.value, HISTORY_DAYS));

  // Plafond de sessions affiché : celui de l'hôte sur un vrai cœur (HostView.sessions.max), le levier simulé en démo seulement.
  const maxSlots = computed(() => slotCeiling(c.gw.live.value, c.system.value.host, levers.value.maxRunning));
  return {
    ...c, maxSlots, groupBy, period, p, levers, all, history, HISTORY_DAYS, HIST_TODAY, cloudCfg, cloudSpent, attention,
    setMaxRunning, setStrategy, setReserve, setLever, applyRecommendation, pause, resume, stop, runOnCloud, repatriate, nudge, raise, pauseOf, capOf, labelOf, colorOf,
  };
}
