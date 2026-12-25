import type { DirectorSpeaker } from "~/utils/persona";

export const speakerRead = (gateway = useGateway()) => ({ key: "director-speaker", fetch: () => gateway<DirectorSpeaker | null>("/api/director/persona").catch(() => null), outside: true });

export function useDirectorSpeaker() {
  const { data } = useRead(...readOf(speakerRead()));
  return { director: computed(() => data.value ?? null) };
}
