// Les teintes que le thème sait porter (`data-tone`, voir assets/css/components/base.css). Une brique traduit ses états en teintes ;
// la couleur de chaque teinte vient du skin actif, jamais d'un composant.
export const TONES = ["active", "ok", "warn", "bad", "neutral"] as const;
export type Tone = (typeof TONES)[number];
