// The two things the talk tab keeps in the address: which view of it is shown (`?lecture=`, next to `?vue=`) and, in the Relations view, the
// centre of the star (`?centre=`, an assignment's name; absent: the orchestrator). Reading is the address's, writing replaces the entry.
import type { CardLecture } from "../utils/cardRelations";

export function useCardLecture() {
  const route = useRoute();
  const go = (query: Record<string, string | undefined>) => { void navigateTo({ query: { ...route.query, ...query } }, { replace: true }); };
  const lecture = computed({
    get: () => cardLecture(route.query.lecture),
    // Leaving the Relations view drops its centre: the address stays as short as what it shows.
    set: (l: CardLecture) => go({ lecture: l === "chat" ? undefined : l, ...(l === "relations" ? {} : { centre: undefined }) }),
  });
  const centre = computed({
    get: () => (typeof route.query.centre === "string" ? route.query.centre : ""),
    set: (name: string) => go({ centre: name || undefined }),
  });
  return { lecture, centre };
}
