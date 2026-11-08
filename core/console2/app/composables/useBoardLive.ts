// Ce qui consomme du quota en ce moment, par carte : les sessions du cœur quand il tourne, celles de la démo sinon.
import { activityOf, burnOf, liveByTask, type Live } from "~/utils/boardModel";
import { liveRoleLabel, sessionMinutes } from "~/utils/sessions";
import type { SessionView } from "@contract";

const PROFILE_ROLE: Record<string, string> = { lecture: "Lecture", cadrage: "Cadrage", build: "Construction", review: "Review" };

export function useBoardLive() {
  const { gw, sessions: demo } = useConsole();
  // La liste est chargée une fois par la page (`useSessions`) ; ici on ne fait que la lire, pour ne pas la recharger par carte.
  const real = { list: useState<SessionView[] | null>("core-sessions", () => null) };
  const nowMs = useState("now", () => Date.now());

  const byTask = computed(() =>
    gw.live.value
      ? liveByTask(real.list.value ?? [], (s): Live | null => (s.state === "running" ? { id: s.id, role: liveRoleLabel(s), minutes: sessionMinutes(s, nowMs.value) ?? 0, costUsd: s.usage?.costUsd } : null))
      : liveByTask(demo.value, (s): Live | null =>
          s.state === "running" || s.state === "waiting-human"
            ? { id: s.id, role: PROFILE_ROLE[s.profile] ?? s.profile, minutes: s.startedMin, costUsd: s.cost, budgetUsd: s.budget, where: s.where, waitingHuman: s.state === "waiting-human" }
            : null),
  );
  const burn = computed(() => burnOf(byTask.value));
  const of = (task: string) => byTask.value.get(task) ?? [];
  // Le cœur dit-il ses sessions ? Sans cela, « à l'arrêt » serait un mensonge : une carte sans session connue reste neutre.
  // Tant que la liste n'est pas arrivée (chargée au montage), on ne sait pas : jamais de faux « à l'arrêt ».
  const known = computed(() => !gw.live.value || (gw.has("sessions") && real.list.value !== null));
  const TERMINAL = ["delivered", "closed", "rejected"];
  const activity = (c: { task: string; step: string; blocker?: string; landing?: { phase: "queued" | "running" }; context?: string; sinceMin?: number; waitingDirector?: unknown; orchestrated?: { held?: true } }) => activityOf(c, byTask.value.has(c.task), known.value, (s) => TERMINAL.includes(s));
  return { byTask, burn, of, activity, known, isLive: (task: string) => byTask.value.has(task) };
}
