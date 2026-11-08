import { freshKeys, LAST_CARD_KEY, nextSeen, parseLastCard, parseSeen, SEEN_KEY, type LastCard } from "~/utils/homeMemory";

// Ce que l'Accueil retient d'une visite à l'autre, gardé dans le navigateur (par appareil, jamais envoyé au cœur). Lu au montage (client seulement) ;
// un stockage indisponible ou illisible donne « rien à reprendre » et aucun « nouveau » : la page fonctionne sans.
// - « Reprendre » : la dernière fiche ouverte.
// - « Nouveau » : les attentes (`keys`) apparues depuis la visite précédente, figée au montage ; ce qui apparaît ensuite le reste jusqu'à la prochaine ouverture.
export function useHomeMemory(keys: () => string[]) {
  const last = ref<LastCard | undefined>();
  const visit = shallowRef<{ seen: string[] | undefined } | null>(null);
  let stored: string[] | undefined;
  onMounted(() => {
    try { last.value = parseLastCard(localStorage.getItem(LAST_CARD_KEY)); } catch { /* stockage indisponible : pas de reprise */ }
    try { stored = parseSeen(localStorage.getItem(SEEN_KEY)); } catch { /* stockage indisponible : rien n'est nouveau */ }
    visit.value = { seen: stored };
  });
  // Chaque changement des attentes est écrit : la prochaine ouverture ne les dira plus nouvelles.
  watch([visit, keys], ([v, current]) => {
    if (!v) return;
    const next = nextSeen(stored, current);
    if (stored && next.join("\n") === stored.join("\n")) return;
    stored = next;
    try { localStorage.setItem(SEEN_KEY, JSON.stringify(next)); } catch { /* stockage indisponible : la mémoire est facultative */ }
  });
  const fresh = computed(() => (visit.value ? freshKeys(keys(), visit.value.seen) : new Set<string>()));
  return { last, fresh };
}

// Écrite par la fiche à chaque carte ouverte.
export function rememberCard(task: string) {
  if (import.meta.server) return;
  try { localStorage.setItem(LAST_CARD_KEY, JSON.stringify({ task, at: Date.now() } satisfies LastCard)); } catch { /* stockage indisponible : la reprise est facultative */ }
}
