// L'échantillon de la machine du cœur (`GET /api/host`, ADR 0007) : jamais dans le snapshot, il change en continu.
// Relu toutes les 10 s, mais seulement tant qu'un écran qui l'affiche est monté ET que l'onglet est visible ;
// arrêté au démontage du dernier consommateur, jamais lancé quand le cœur ne le produit pas (mock, cœur sans `host`).
import type { HostView } from "@contract";

export const HOST_POLL_MS = 10_000;

let timer: ReturnType<typeof setInterval> | undefined;
let consumers = 0;

export function useHost() {
  const gw = useGateway();
  const sample = useState<HostView | null>("host-sample", () => null);
  const error = useState<string | null>("host-error", () => null);
  const loading = useState("host-loading", () => false);
  const wanted = () => consumers > 0 && gw.live.value && gw.has("host") && document.visibilityState === "visible";

  async function read() {
    if (loading.value) return;
    loading.value = true;
    try {
      sample.value = await $fetch<HostView>("/api/host");
      error.value = null;
    } catch (e) {
      // Un échantillon périmé reste affiché avec son âge ; l'erreur est dite, jamais une valeur inventée.
      error.value = (e as { data?: { message?: string } }).data?.message ?? (e as Error).message;
    } finally {
      loading.value = false;
    }
  }

  function sync() {
    if (wanted() && !timer) { void read(); timer = setInterval(read, HOST_POLL_MS); }
    else if (!wanted() && timer) { clearInterval(timer); timer = undefined; }
  }

  if (import.meta.client) {
    onMounted(() => { consumers += 1; document.addEventListener("visibilitychange", sync); sync(); });
    onBeforeUnmount(() => { consumers -= 1; document.removeEventListener("visibilitychange", sync); sync(); });
    watch([gw.live, () => gw.has("host")], sync);
  }
  return { sample, error, loading, refresh: read };
}
