// Appelle `fn` tout de suite, puis toutes les `ms`, tant que le composant est monté et que l'onglet est visible ; au retour de l'onglet,
// il l'appelle à nouveau tout de suite. Un onglet caché n'interroge personne.
export function usePoll(fn: () => unknown, ms: number) {
  if (!import.meta.client) return;
  let timer: ReturnType<typeof setInterval> | undefined;
  const sync = () => {
    clearInterval(timer);
    timer = undefined;
    if (document.hidden) return;
    void fn();
    timer = setInterval(() => void fn(), ms);
  };
  onMounted(() => { document.addEventListener("visibilitychange", sync); sync(); });
  onBeforeUnmount(() => { document.removeEventListener("visibilitychange", sync); clearInterval(timer); });
}
