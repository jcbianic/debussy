// Le superviseur choisi sur le board (SUP-16), dans l'URL : ?sup=<id>&tab=…&gray=1 (utils/supervisionBoard.ts selectionOf). Un rechargement
// ou un lien garde la même vue ; changer de superviseur revient à son premier onglet.
import { selectionOf, selectionQuery, type Selection, type Tab } from "~/utils/supervisionBoard";

export function useBoardSelection() {
  const route = useRoute();
  const router = useRouter();
  const sel = computed<Selection>(() => selectionOf(route.query));
  const set = (next: Selection) => void router.replace({ query: selectionQuery(route.query, next) as Record<string, string> });
  // Un clic sur la puce choisie la relâche ; sur une autre, ouvre sa fiche à son premier onglet.
  const pick = (id: string | null) => set({ sup: !id || sel.value.sup === id ? null : id, tab: id === "boardmaster" ? "rapport" : "tickets", gray: sel.value.gray });
  const tab = (t: Tab) => set({ ...sel.value, tab: t });
  const gray = (on: boolean) => set({ ...sel.value, gray: on });
  const open = (id: string, t: Tab) => set({ sup: id, tab: t, gray: sel.value.gray });
  return { sel, pick, tab, gray, open };
}
