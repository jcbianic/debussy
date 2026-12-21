// Reading is the address's, writing replaces the entry. Leaving the Relations view drops its centre: the address stays as short as what it shows.
import type { CardLecture } from "../utils/cardRelations";

export function useCardLecture() {
  const route = useRoute();
  const go = (query: Record<string, string | undefined>) => { void navigateTo({ query: { ...route.query, ...query } }, { replace: true }); };
  const lecture = computed({
    get: () => cardLecture(route.query.lecture),
    set: (l: CardLecture) => go({ lecture: l === "chat" ? undefined : l, ...(l === "relations" ? {} : { centre: undefined }) }),
  });
  const centre = computed({
    get: () => (typeof route.query.centre === "string" ? route.query.centre : ""),
    set: (name: string) => go({ centre: name || undefined }),
  });
  return { lecture, centre };
}
