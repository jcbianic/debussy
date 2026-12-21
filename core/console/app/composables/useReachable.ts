import { CURTAIN_SHOWN_MS, REACHABLE, reachAfterRead, reachRetry, reachReturn, reachWait, type Reach } from "../utils/reachable";

const PROBE_MS = 1500;
const probes = sharedTimers();
const probing = Symbol("reachable");

const reach = () => useState<Reach>("reachable", () => REACHABLE);

export function useReachableReport() {
  const r = reach();
  return (failed: boolean) => { r.value = reachAfterRead(r.value, failed, Date.now()); };
}

export function useReachable() {
  const r = reach();
  const state = computed(() => r.value.state);
  const app = useRuntimeConfig().app;
  let release: (() => void) | undefined;
  let stop: (() => void) | undefined;
  let busy = false;

  async function served(): Promise<string | undefined> {
    const url = `/${app.baseURL}/${app.buildAssetsDir}/builds/latest.json`.replace(/\/+/g, "/");
    try { return (await $fetch<{ id?: string }>(url, { cache: "no-cache" })).id; } catch { return undefined; }
  }

  async function back() {
    const left = r.value.since + CURTAIN_SHOWN_MS - Date.now();
    if (left > 0) await new Promise((done) => setTimeout(done, left));
    if (reachReturn(await served(), app.buildId) === "reload") { await reloadNuxtApp(); return; }   // the curtain stays until the page does
    await refreshNuxtData().catch(() => {});
    r.value = REACHABLE;
  }

  async function probe() {
    if (busy) return;
    busy = true;
    try {
      r.value = reachWait(r.value, Date.now());
      if (r.value.state !== "down") return;
      await $fetch("/api/health", { cache: "no-cache" });
      await back();
    } catch { /* still out of reach: the next probe */ } finally { busy = false; }
  }

  const timer = probes.follow(() => void probe(), PROBE_MS);
  onMounted(() => {
    stop = watch(state, (s) => {
      if (s === "down") { release ??= pausePolling(); timer.to(probing); }
      else if (s === "failed") timer.release();   // nothing answers: the polls stay quiet, until the Director tries again
      else { timer.release(); release?.(); release = undefined; }
    }, { immediate: true });
  });
  onBeforeUnmount(() => { stop?.(); timer.release(); release?.(); release = undefined; });

  return { state, retry: () => { r.value = reachRetry(r.value, Date.now()); } };
}
