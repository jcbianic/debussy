// Une horloge locale, pour ce qui se compte en secondes : elle ne bat que tant que le composant est monté, que `active` est vrai et que
// l'onglet est visible, et se remet à l'heure au retour. L'horloge partagée (`useState("now")`) ne bat que toutes les 30 s.
export function useTicker(ms: number, active: Ref<boolean> | ComputedRef<boolean> = ref(true)) {
  const now = ref(Date.now());
  if (import.meta.client) {
    let timer: ReturnType<typeof setInterval> | undefined;
    const sync = () => {
      clearInterval(timer);
      timer = undefined;
      if (!active.value || document.hidden) return;
      now.value = Date.now();
      timer = setInterval(() => (now.value = Date.now()), ms);
    };
    onMounted(() => { document.addEventListener("visibilitychange", sync); sync(); });
    onBeforeUnmount(() => { document.removeEventListener("visibilitychange", sync); clearInterval(timer); });
    watch(active, sync);
  }
  return now;
}
