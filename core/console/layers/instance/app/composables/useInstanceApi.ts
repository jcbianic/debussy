// Le relais de la passerelle pour l'instance : une fonction par route, aucune règle. Les formes sont dans utils/instance.ts.
import type { About, UpdateCheck } from "../utils/instance";

export const useInstanceApi = () => ({
  about: () => $fetch<About>("/api/instance"),
  /** Interroge le dépôt de Debussy : quelques secondes, sur demande seulement. */
  check: () => $fetch<UpdateCheck>("/api/instance/update"),
});
