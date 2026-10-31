import type { PullDiffView, ReleasePullDetailView } from "../../contract-guildery/releases";

const POLL_MS = 20_000;
const msg = (e: unknown) => (e as { statusMessage?: string; message?: string }).statusMessage ?? (e as Error).message;

// La fiche d'une PR de la release lue au cœur (lecture seule), relue toutes les 20 s tant que la page est ouverte, et son diff à la demande.
export function usePullDetail(id: () => string, n: () => string) {
  const detail = ref<ReleasePullDetailView | null>(null);
  const error = ref("");
  const missing = ref(false);
  const now = ref(Date.now());
  const diff = ref<PullDiffView | null>(null);
  const diffError = ref("");
  const diffBusy = ref(false);
  const ctx = ref<"3" | "fn" | "all">("3");
  const base = () => `/api/release/${encodeURIComponent(id())}/pr/${encodeURIComponent(n())}`;

  async function load() {
    try { detail.value = await $fetch<ReleasePullDetailView>(base()); error.value = ""; missing.value = false; }
    catch (e) { missing.value = (e as { statusCode?: number }).statusCode === 404; error.value = msg(e); }
    now.value = Date.now();
  }
  async function loadDiff(c?: "3" | "fn" | "all") {
    if (c) ctx.value = c;
    diffBusy.value = true; diffError.value = "";
    try { diff.value = await $fetch<PullDiffView>(`${base()}/diff`, { query: { ctx: ctx.value } }); }
    catch (e) { diff.value = null; diffError.value = msg(e); }
    diffBusy.value = false;
  }
  function start(): () => void {
    load();
    const t = setInterval(load, POLL_MS);
    const tick = setInterval(() => { now.value = Date.now(); }, 30_000);
    return () => { clearInterval(t); clearInterval(tick); };
  }
  return { detail, error, missing, now, diff, diffError, diffBusy, ctx, load, loadDiff, start };
}
