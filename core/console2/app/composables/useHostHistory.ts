// L'historique de la machine (page Machine › Historique) : lu au cœur (`GET /api/host/history?period=`, contract-guildery/host-history.ts), relu toutes les
// 5 min (le rythme des relevés) et à chaque changement de période. Rien en démo : le cœur seul a des relevés. `missing` : ce cœur ne sert pas la route.
import type { HostHistoryPeriod, HostHistoryView } from "../../contract-guildery/host-history";

export const HOST_HISTORY_POLL_MS = 300_000;

export function useHostHistory() {
  const gw = useGateway();
  const served = computed(() => gw.live.value && gw.has("host"));
  const period = useState<HostHistoryPeriod>("host-history-period", () => "24h");
  const view = useState<HostHistoryView | null>("host-history-view", () => null);
  const error = useState("host-history-error", () => "");
  const missing = useState("host-history-missing", () => false);

  async function refresh() {
    if (!served.value) return;
    const asked = period.value;
    try {
      const read = await gw.get<HostHistoryView>("/api/host/history", { period: asked });
      if (asked !== period.value) return;   // la période a changé pendant la lecture : la réponse suivante fait foi
      view.value = read;
      error.value = "";
      missing.value = false;
    } catch (e) {
      if (asked !== period.value) return;
      view.value = null;
      missing.value = [404, 501].includes(httpStatus(e) ?? 0);
      error.value = missing.value ? "" : httpMessage(e);
    }
  }

  usePoll(refresh, HOST_HISTORY_POLL_MS);
  if (import.meta.client) watch(period, () => { view.value = null; void refresh(); });
  return { view, error, missing, period, served };
}
