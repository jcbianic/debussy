// L'onglet Post-mortem d'une carte livrée tel qu'il se montre. Trois états : celui du cœur (réel, ADR 0005 et 0007 : le déterministe vient du cœur, l'issue et le constaté
// de l'humain), la proposition de la démo (à valider), rien. Sans Vue ni passerelle (composables/usePostmortemOrchestrator donne les faits, components/card/PostmortemView.vue
// affiche). Le formulaire, du brouillon à la commande, est celui d'utils/postmortem.
import type { Postmortem, PostmortemDisplay } from "../data/types.ts";
import { ago } from "./format.ts";

export const PM_OUTCOME_VIEW = {
  atteint: { icon: "i-lucide-circle-check", text: "Effet attendu atteint", tone: "ok" },
  partiel: { icon: "i-lucide-circle-alert", text: "Effet attendu en partie atteint", tone: "warn" },
  "manqué": { icon: "i-lucide-circle-x", text: "Effet attendu manqué", tone: "bad" },
} as const;
export const PM_OUTCOME_LABEL: Record<string, string> = { atteint: "Atteint", partiel: "Partiel", "manqué": "Manqué" };

// La piste « délai contre cible » : le remplissage et le repère de la cible, en % de la plus grande des deux durées.
export type DelayBar = { late: boolean; fill: number; mark: number };
export function delayBar(deliveryMin: number | undefined, targetMin: number | undefined): DelayBar | undefined {
  if (deliveryMin === undefined || targetMin === undefined) return undefined;
  const scale = Math.max(targetMin, deliveryMin, 1);
  return { late: deliveryMin > targetMin, fill: Math.min(100, (deliveryMin / scale) * 100), mark: Math.min(100, (targetMin / scale) * 100) };
}
// La proposition de la démo : même piste, sans le plancher de 1 minute.
export function proposalBar(pm: Pick<Postmortem, "deliveryMin" | "targetMin">): DelayBar {
  const scale = Math.max(pm.targetMin, pm.deliveryMin);
  return { late: pm.deliveryMin > pm.targetMin, fill: Math.min(100, (pm.deliveryMin / scale) * 100), mark: Math.min(100, (pm.targetMin / scale) * 100) };
}

// Le toast d'un enregistrement : les suites écrites sont envoyées au cœur.
export const postmortemSavedNote = (wrote: number): string | undefined => (wrote ? `${wrote} suite${wrote > 1 ? "s" : ""} envoyée${wrote > 1 ? "s" : ""} au cœur.` : undefined);

export type PostmortemFacts = {
  pm: Postmortem | undefined;             // la proposition de la démo
  core: PostmortemDisplay | undefined;    // le post-mortem du cœur (« à écrire » ou « écrit »)
  canWrite: boolean;                      // le cœur reçoit un post-mortem (commande `postmortem`)
  canEdit: boolean;                       // et l'interface le propose (jamais en démo)
  editing: boolean;
  sending: boolean;
  problem: string | null;
};
export type PostmortemVM = {
  kind: "core" | "proposal" | "empty";
  pm: Postmortem | undefined;
  core: PostmortemDisplay | undefined;
  // Le formulaire n'existe que si le cœur reçoit un post-mortem : sinon, l'écrire n'est offert à personne.
  showForm: boolean;
  readOnlyNote: boolean;                  // « à écrire » mais personne ne peut l'écrire
  canEdit: boolean;
  editing: boolean;
  sending: boolean;
  problem: string | null;
  coreBar?: DelayBar;
  proposalBar?: DelayBar;
  recorded: string;
};
export function presentPostmortem(f: PostmortemFacts): PostmortemVM {
  const kind = f.core ? "core" : f.pm ? "proposal" : "empty";
  return {
    kind, pm: f.pm, core: f.core,
    showForm: !!f.core && f.canWrite && (f.core.status === "à écrire" || f.editing),
    readOnlyNote: !!f.core && !f.canWrite && f.core.status === "à écrire",
    canEdit: f.canEdit, editing: f.editing, sending: f.sending, problem: f.problem,
    coreBar: f.core ? delayBar(f.core.deliveryMin, f.core.targetMin) : undefined,
    proposalBar: !f.core && f.pm ? proposalBar(f.pm) : undefined,
    recorded: f.core?.recordedMin === undefined ? "" : ago(f.core.recordedMin),
  };
}
