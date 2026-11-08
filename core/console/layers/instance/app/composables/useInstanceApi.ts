// Le relais de la passerelle pour l'instance : une fonction par route, aucune règle. Les formes sont dans utils/instance.ts.
import type { About, InstanceTold, UpdateCheck, Upkeep } from "../utils/instance";

export const useInstanceApi = () => ({
  about: () => $fetch<About>("/api/instance"),
  /** La dernière vérification des mises à jour (la passerelle vérifie seule, au démarrage puis toutes les 6 h) ; `fresh` : une
   * vérification maintenant, qui interroge le dépôt de Debussy (quelques secondes). */
  update: (fresh = false) => $fetch<UpdateCheck>("/api/instance/update", { query: fresh ? { fresh: true } : {} }),
  upkeep: () => $fetch<Upkeep>("/api/instance/upkeep"),
  /** À la session de l'instance ; la première fois, elle est démarrée avec sa consigne (le texte peut alors être vide). */
  tell: (text: string) => $fetch<InstanceTold>("/api/instance/session", { method: "POST", body: { text } }),
  restart: () => $fetch<{ asked_at: string }>("/api/instance/restart", { method: "POST" }),
  /** Mettre Debussy à jour (le Directeur seul) : le `debussy start` qui tourne tire son checkout, se resynchronise, et repart sur le
   * nouveau code. */
  apply: () => $fetch<{ asked_at: string }>("/api/instance/update", { method: "POST" }),
});
