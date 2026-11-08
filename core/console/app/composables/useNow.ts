// L'heure courante pour les durées de ce qui tourne encore : la même au rendu serveur et à l'hydratation (useState la transmet), puis
// elle avance chaque seconde côté navigateur. À appeler dans une page, à passer en props aux présentateurs.
export function useNow() {
  const now = useState("now", () => Date.now());
  onMounted(() => {
    const timer = setInterval(() => { now.value = Date.now(); }, 1000);
    onBeforeUnmount(() => clearInterval(timer));
  });
  return now;
}
