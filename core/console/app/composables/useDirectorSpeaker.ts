// How the Director is shown in a conversation, read once (GET /api/director/persona): their login's name and whether they have an image.
// Not polled; a failed read answers null and the Director is drawn as « Directeur », without an image.
import type { DirectorSpeaker } from "~/utils/persona";

export function useDirectorSpeaker() {
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const { data } = useAsyncData("director-speaker", () => gateway<DirectorSpeaker | null>("/api/director/persona").catch(() => null));
  return { director: computed(() => data.value ?? null) };
}
