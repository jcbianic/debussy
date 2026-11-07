const CLOCK_MS = 30_000;

// Charge le premier snapshot côté serveur (premier affichage avec les vraies données), puis ouvre le flux dans le navigateur.
export default defineNuxtPlugin(async () => {
  const gw = useGateway();
  const now = useState("now", () => Date.now());
  // D'où viennent les données : lu à l'exécution côté serveur (NUXT_CORE_URL ou CONSOLE_CORE_URL), jamais figé au build.
  const source = useState<"live" | "mock">("data-source", () => "mock");
  if (import.meta.server) source.value = useRuntimeConfig().coreUrl ? "live" : "mock";
  if (import.meta.server) await gw.refresh();
  if (import.meta.client) {
    if (!gw.snapshot.value) await gw.refresh();
    gw.connect();
    // L'horloge des durées affichées (« depuis 12 min ») : un tic toutes les 30 s, à la minute près que l'affichage montre. Un tic
    // recalcule les durées de toutes les cartes ; il s'arrête dans un onglet caché et se remet à l'heure au retour.
    // Ce qui compte en secondes a la sienne (`useTicker`) : le bandeau de reconnexion et l'âge des capteurs.
    let timer: ReturnType<typeof setInterval> | undefined;
    const sync = () => {
      clearInterval(timer);
      timer = undefined;
      if (document.hidden) return;
      now.value = Date.now();
      timer = setInterval(() => (now.value = Date.now()), CLOCK_MS);
    };
    document.addEventListener("visibilitychange", sync);
    sync();
  }
});
