// Le relais de la passerelle pour l'instance : une fonction par route, aucune règle. Les formes sont dans utils/instance.ts.
import type { About, InstanceTold, UpdateCheck, Upkeep } from "../utils/instance";

export const useInstanceApi = () => ({
  about: () => $fetch<About>("/api/instance"),
  /** Interroge le dépôt de Debussy : quelques secondes, sur demande seulement. */
  check: () => $fetch<UpdateCheck>("/api/instance/update"),
  upkeep: () => $fetch<Upkeep>("/api/instance/upkeep"),
  /** À la session de l'instance ; la première fois, elle est démarrée avec sa consigne (le texte peut alors être vide). */
  tell: (text: string) => $fetch<InstanceTold>("/api/instance/session", { method: "POST", body: { text } }),
  restart: () => $fetch<{ asked_at: string }>("/api/instance/restart", { method: "POST" }),
});
