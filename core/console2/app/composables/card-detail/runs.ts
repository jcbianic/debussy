// Les runs de tests d'une carte. `demo` les fait avancer (un seul timer pour tous les runs en cours, côté client) et les relance ; un cœur sert les siens, sans relance.
import type { CardDetail, TestRun } from "~/data/types";
import { hasRunning, rerunOf, revealedRuns, stepRun } from "~/utils/cardDemo";
import type { CardCtx } from "./context";

// Timer global partagé : un seul setInterval pour tous les runs en cours.
let liveTimer: ReturnType<typeof setInterval> | undefined;

export function useRuns(ctx: CardCtx) {
  const { id, card, demo } = ctx;
  const state = useState<Record<string, TestRun[]>>("card-runs", () => ({}));
  const rawRuns = computed<TestRun[]>(() => (demo.value ? state.value[id.value] : undefined) ?? ctx.baseDetail.value.runs);
  const runningCount = computed(() => rawRuns.value.filter((r) => r.state === "running").length);

  const syncTimer = () => {
    if (!import.meta.client) return;
    if (hasRunning(state.value)) {
      if (liveTimer) return;
      liveTimer = setInterval(() => {
        const cur = state.value;
        if (!hasRunning(cur)) { clearInterval(liveTimer); liveTimer = undefined; return; }
        state.value = Object.fromEntries(Object.entries(cur).map(([k, l]) => [k, l.map((r) => stepRun(r))]));
        if (!hasRunning(state.value)) { clearInterval(liveTimer); liveTimer = undefined; }
      }, 1200);
    } else if (liveTimer) { clearInterval(liveTimer); liveTimer = undefined; }
  };
  // Runs en direct : on part de la donnée de base, puis un timer unique les fait avancer.
  const ensureRuns = () => {
    if (!demo.value) return;
    if (!state.value[id.value]) state.value = { ...state.value, [id.value]: ctx.baseDetail.value.runs };
    syncTimer();
  };
  watch([id, () => card.value?.step], ensureRuns, { immediate: true });

  // Relance d'un run : un nouveau run « en cours » en tête, qui progresse comme les autres.
  function rerun(runId: string) {
    const src = rawRuns.value.find((r) => r.id === runId);
    if (!src) return;
    state.value = { ...state.value, [id.value]: [rerunOf(src, Date.now()), ...rawRuns.value] };
    syncTimer();
  }
  const patch = (d: CardDetail): CardDetail => ({ ...d, runs: revealedRuns(rawRuns.value) });
  return { rawRuns, runningCount, rerun, patch };
}
