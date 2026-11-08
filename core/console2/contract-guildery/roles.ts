// Rôles et modèles (extension Guildery, `GET /api/roles`, console2/gateway/guildery_gateway/roles.py ; capacité `roles-models`, testée par
// `gw.provides`, jamais par `unavailable`) : ce que chaque rôle de session tourne (modèle, effort, budget, skill, actif), pour l'instance (le
// template) et pour chaque board, avec la source de chaque valeur et ce que le lancement applique. Lecture seule. Le mot « profil » est celui des
// sessions de la passerelle (sessions.py) : ici, un rôle.
export type RoleFieldKey = "model" | "effort" | "budget" | "skill" | "enabled";
// `applied` faux : aucun lancement n'applique ce champ. `value` null : « pas de valeur » est un état, `source` le dit.
export type RoleField<V = string | number | boolean | null> = { value: V; source: string; applied: boolean };
// inherit : hérité du template ; over : surchargé par le fichier du board ; na : sans objet (le rôle est désactivé là).
export type BoardFieldState = "inherit" | "over" | "na";
export type BoardRoleField<V = string | number | boolean | null> = RoleField<V> & { state: BoardFieldState };
// inherit | over | off (désactivé ici) | offInh (désactivé par le template) | re (réactivé ici).
export type BoardRoleState = "inherit" | "over" | "off" | "offInh" | "re";
export type RoleTemplate = {
  model: RoleField<string | null>; modelId: string;
  effort: RoleField<string | null>; budget: RoleField<number | null>;
  alert: RoleField<number | null> | null;    // les builders (BUILD_ALERT_USD)
  total: RoleField<number | null> | null;    // `card` : les runs ensemble (CARD_BUDGET_USD)
  skill: RoleField<string | null>; enabled: RoleField<boolean>;
};
export type BoardRole = {
  state: BoardRoleState;
  model: BoardRoleField<string | null>; effort: BoardRoleField<string | null>; budget: BoardRoleField<number | null>;
  skill: BoardRoleField<string | null>; enabled: BoardRoleField<boolean>;
};
export type RoleView = { key: string; dept: string | null; session: boolean; template: RoleTemplate; boards: Record<string, BoardRole> };
export type RolesBoardView = {
  id: string; label: string;
  wired: boolean;                      // faux : aucun lancement ne passe encore ce board (ou il est `declared-not-wired`) : ses surcharges sont montrées, non appliquées
  why: string | null;                  // la raison quand `wired` est faux
  status: string | null; file: string;
  faults: string[];                    // fichier illisible ou bloc `roles` invalide : refusé en entier, aucune surcharge montrée
  summary: { fields: number; disabled: number; reenabled: number };
};
export type RolesView = {
  rev: string; at: string; permission: "bypassPermissions";
  models: { key: string; id: string }[]; skills: string[]; boards: RolesBoardView[]; roles: RoleView[];
};
