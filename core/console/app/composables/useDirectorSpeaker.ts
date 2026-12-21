import type { DirectorSpeaker } from "~/utils/persona";

export function useDirectorSpeaker() {
  const gateway = useGateway();
  const { data } = useRead("director-speaker", () => gateway<DirectorSpeaker | null>("/api/director/persona").catch(() => null));
  return { director: computed(() => data.value ?? null) };
}
