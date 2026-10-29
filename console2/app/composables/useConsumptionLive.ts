// La consommation réelle du cœur (`GET /api/consumption`, ADR 0009), lue pour la période affichée et celle d'avant. Pas de minuterie : on relit
// à l'ouverture, au changement de période, et quand une session démarre ou se termine (`sessionsRunning`), comme les sessions.
// `gw.has('consumption')` n'est pas fiable ici (un ancien cœur ne déclare pas ses features, ADR 0007) : l'état vient de la réponse.
import type { ConsumptionRow } from "@contract";
import type { HistRow } from "~/data/types";
import { periods, type Period } from "~/utils/consumption";
import { knowledge, liveToday, toHistRow, type Knowledge } from "~/utils/consumptionLive";

export type ConsumptionStatus = "loading" | "ready" | "unsupported" | "error";
const MAX_DAYS = 90;
const message = (e: unknown) => (e as { data?: { message?: string } }).data?.message ?? (e as Error).message;

export function useConsumptionLive() {
  const gw = useGateway();
  const { period } = useControl();
  const nowMs = useState("now", () => Date.now());
  const raw = useState<ConsumptionRow[] | null>("consumption-rows", () => null);
  const askedDays = useState("consumption-days", () => 0);
  const status = useState<ConsumptionStatus>("consumption-status", () => "loading");
  const error = useState<string | null>("consumption-error", () => null);
  const loading = useState("consumption-loading", () => false);
  // La période courante, la précédente, et un jour de plus : la fenêtre du cœur est glissante, pas calendaire.
  const wanted = computed(() => Math.min(MAX_DAYS, 2 * period.value + 1));

  async function reload() {
    if (loading.value || !gw.live.value) return;
    loading.value = true;
    const days = wanted.value;
    try {
      const body = await $fetch<{ days: number; rows: ConsumptionRow[] }>("/api/consumption", { query: { days } });
      raw.value = body.rows;
      askedDays.value = days;
      status.value = "ready";
      error.value = null;
    } catch (e) {
      const code = (e as { statusCode?: number; status?: number }).statusCode ?? (e as { status?: number }).status;
      if (code === 404) { status.value = "unsupported"; error.value = null; }
      else { error.value = message(e); if (!raw.value) status.value = "error"; }
    } finally {
      loading.value = false;
    }
  }
  if (import.meta.client) {
    onMounted(reload);
    watch(wanted, (d) => { if (d > askedDays.value) void reload(); });
    watch(() => gw.snapshot.value?.sessionsRunning, reload);
  }

  const rows = computed<HistRow[]>(() => (raw.value ?? []).map((r) => toHistRow(r, nowMs.value)));
  // La profondeur réelle : du jour de la plus ancienne ligne jusqu'à aujourd'hui. Atteindre la borne demandée veut dire « au moins ».
  const available = computed(() => (rows.value.length ? Math.max(...rows.value.map((r) => r.day)) + 1 : 0));
  const atLeast = computed(() => askedDays.value > 0 && available.value >= askedDays.value);
  const p = computed<Period<HistRow>>(() => periods(rows.value, period.value, Math.max(1, available.value)));
  const today = computed(() => liveToday(nowMs.value));
  const know = computed<Knowledge>(() => knowledge(p.value.cur));
  return { rows, status, error, reload, p, today, available, atLeast, know, period };
}
