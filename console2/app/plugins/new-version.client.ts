// Une page ouverte sur une ancienne release se recharge toute seule à sa prochaine navigation : ses assets et son API sont ceux
// d'une version que le superviseur a remplacée. Pas de bouton à cliquer, pas d'écran cassé au milieu d'une action.
export default defineNuxtPlugin(() => {
  const { public: pub } = useRuntimeConfig();
  if (pub.buildId === "dev") return;
  const stale = useState("stale-build", () => false);
  const poll = async () => {
    try {
      const bg = await $fetch<{ active: { release: string } | null }>("/__bg/state", { retry: 0 });
      if (bg.active) stale.value = bg.active.release !== pub.buildId;
    } catch {
      // Le proxy ne répond pas pendant un redémarrage : on garde la dernière valeur.
    }
  };
  // Pas de sonde dans un onglet caché : elle repart, tout de suite, quand il revient.
  let timer: ReturnType<typeof setInterval> | undefined;
  const sync = () => {
    clearInterval(timer);
    timer = undefined;
    if (document.hidden) return;
    void poll();
    timer = setInterval(poll, 4000);
  };
  document.addEventListener("visibilitychange", sync);
  sync();
  useRouter().beforeEach((to, from) => {
    if (!stale.value || to.fullPath === from.fullPath) return;
    window.location.assign(to.fullPath);
    return false;
  });
});
