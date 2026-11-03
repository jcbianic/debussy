// L'état du superviseur de déploiement (`/__bg/state`, hérité de Debussy), relu toutes les 2 s tant que la page qui l'affiche est ouverte.
export type Bg = { active: { release: string; port: number } | null; candidate?: { release: string; ready: boolean; status: string; step?: string; error?: string } | null; swap?: { release: string } | null; history?: { release: string; at: string; state: string; note?: string }[] };

export function useSupervisor() {
  const bg = ref<Bg | null>(null);
  async function poll() { try { bg.value = await $fetch<Bg>("/__bg/state", { retry: 0 }); } catch { bg.value = null; } }
  usePoll(poll, 2000);
  return { bg };
}
