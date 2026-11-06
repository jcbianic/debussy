// Rôles et modèles : le modèle de vue pur de la page (variante C3), à partir de `GET /api/roles` (contract-guildery/roles.ts). Aucune valeur
// n'est inventée : chaque cellule porte sa source, et ce que le lancement n'applique pas (le skill, le budget qu'un lanceur impose, une
// surcharge d'un board pas encore câblé) est marqué, jamais caché.
import type { SettingsFeature } from "@contract";
import type { BoardRole, BoardRoleField, BoardRoleState, RoleFieldKey, RolesBoardView, RolesView, RoleView } from "../../contract-guildery/roles";

export const NOT_APPLIED = "non appliqué";
export const NO_EFFECT = "sans effet tant que le board n'est pas câblé";
const NO_EFFECT_SHORT = "sans effet : board non câblé";   // la fin des phrases « Désactivé » / « Réactivé » d'un board que rien ne lance : elles disent un effet qui n'a pas lieu

const GLYPHS: Record<BoardRoleState, string> = { inherit: "=", over: "●", off: "⌀", offInh: "⌀", re: "↺" };
export const stateGlyph = (state: BoardRoleState): string => GLYPHS[state];

export const STATE_LABELS: Record<BoardRoleState, string> = {
  inherit: "hérité", over: "surchargé", off: "désactivé ici", offInh: "désactivé par le template", re: "réactivé ici",
};

const shortId = (id: string) => id.replace(/^claude-/, "");
const usd = (n: number) => `${String(n).replace(".", ",")} $`;
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n > 1 ? many : one}`;

// Un board dont le fichier est refusé n'a aucune surcharge : le cœur le dit déjà, la vue ne s'y fie pas pour autant.
const faulty = (board: RolesBoardView | undefined) => !board || board.faults.length > 0;

// Le rôle tel qu'un board le voit : hérité du template quand le board est en faute.
function atBoard(role: RoleView, board: RolesBoardView): BoardRole {
  const on = role.boards[board.id];
  if (on && !faulty(board)) return on;
  const t = role.template;
  const inh = <V,>(f: { value: V; source: string; applied: boolean }): BoardRoleField<V> => ({ ...f, state: "inherit" });
  return { state: t.enabled.value ? "inherit" : "offInh", model: inh(t.model), effort: inh(t.effort), budget: inh(t.budget), skill: inh(t.skill), enabled: inh(t.enabled) };
}

export function boardSummary(board: RolesBoardView): string {
  if (board.faults.length) return "bloc roles invalide";
  const { fields, disabled, reenabled } = board.summary;
  const parts = [fields && `${plural(fields, "champ surchargé", "champs surchargés")}`, disabled && `${plural(disabled, "rôle désactivé", "rôles désactivés")}`, reenabled && `${plural(reenabled, "rôle réactivé", "rôles réactivés")}`].filter(Boolean);
  if (!parts.length) return "Aucune surcharge";
  return parts.join(" · ") + (board.wired ? "" : `, ${NO_EFFECT}`);
}

// Pourquoi les surcharges de certains boards ne changent rien (le `why` du cœur), en une phrase ; null quand tous les boards sont câblés.
export function notWiredNote(view: RolesView): string | null {
  const off = view.boards.filter((b) => !b.wired);
  if (!off.length) return null;
  const whys = [...new Set(off.map((b) => b.why).filter((w): w is string => !!w))];
  return `Surcharges sans effet : ${off.map((b) => b.label).join(", ")}${whys.length ? ` (${whys.join(" ; ")})` : ""}.`;
}

export type RoleDot = { board: string; label: string; state: BoardRoleState; glyph: string; title: string };
export type RoleRow = {
  key: string; dept: string | null; enabled: boolean; model: string; effort: string; skill: { text: string; none: boolean };
  dots: RoleDot[];
};
export type RoleTier = { key: string | null; id: string; label: string; rows: RoleRow[] };

const modelText = (v: string | null) => v ?? "pas de valeur";
const effortText = (v: string | null) => v ?? "défaut du modèle";
const skillText = (v: string | null) => v ?? "aucun skill";

function rowOf(role: RoleView, boards: RolesBoardView[]): RoleRow {
  const t = role.template;
  return {
    key: role.key, dept: role.dept, enabled: t.enabled.value, model: modelText(t.model.value), effort: effortText(t.effort.value),
    skill: { text: skillText(t.skill.value), none: t.skill.value === null },
    dots: boards.map((b) => { const state = atBoard(role, b).state; return { board: b.id, label: b.label, state, glyph: stateGlyph(state), title: `${b.label} : ${STATE_LABELS[state]}` }; }),
  };
}

// Un écart au template : un rôle surchargé, désactivé ou réactivé dans au moins un board (un rôle seulement désactivé par le template n'en est pas un).
const deviates = (row: RoleRow) => row.dots.some((d) => d.state === "over" || d.state === "off" || d.state === "re");

// Les rôles par palier de modèle, le plus lent d'abord (l'ordre inverse de `models`), puis ceux sans modèle servi ; un palier vide n'est pas rendu.
export function roleTiers(view: RolesView, onlyDeviations = false): RoleTier[] {
  const tiers: RoleTier[] = [...view.models].reverse().map((m) => ({ key: m.key, id: m.id, label: `modèle ${m.key}`, rows: [] }));
  const none: RoleTier = { key: null, id: "", label: "modèle non servi", rows: [] };
  for (const role of view.roles) {
    const row = rowOf(role, view.boards);
    if (onlyDeviations && !deviates(row)) continue;
    (tiers.find((t) => t.key === role.template.model.value) ?? none).rows.push(row);
  }
  return [...tiers, none].filter((t) => t.rows.length);
}

export type CellKind = "template" | "inherit" | "over" | "na" | "off" | "re";
export type DetailCell = {
  column: string; kind: CellKind; text: string; sub?: string; glyph?: string;
  caption: string; source: string; marks: string[];
};
export type DetailColumn = { id: string; label: string; status: "instance" | "câblé" | "non câblé" };
export type DetailRow = { field: RoleFieldKey; label: string; cells: DetailCell[] };
export type RoleDetail = { key: string; dept: string | null; model: string; columns: DetailColumn[]; rows: DetailRow[]; meaning: { board: string; label: string; text: string }[] };

const FIELD_LABELS: Record<RoleFieldKey, string> = { model: "Modèle", effort: "Effort", budget: "Budget", skill: "Skill", enabled: "Actif" };
const FIELDS = Object.keys(FIELD_LABELS) as RoleFieldKey[];
const FIELD_NAMES: Record<RoleFieldKey, string> = { model: "modèle", effort: "effort", budget: "budget", skill: "skill", enabled: "actif" };

function valueText(field: RoleFieldKey, value: string | number | boolean | null): string {
  if (field === "enabled") return value ? "oui" : "non";
  if (field === "model") return modelText(value as string | null);
  if (field === "effort") return effortText(value as string | null);
  if (field === "skill") return skillText(value as string | null);
  return typeof value === "number" ? usd(value) : "pas de budget";
}

export function roleDetail(view: RolesView, key: string): RoleDetail | null {
  const role = view.roles.find((r) => r.key === key);
  if (!role) return null;
  const t = role.template;
  const idOf = (k: unknown) => { const m = view.models.find((x) => x.key === k); return m ? shortId(m.id) : undefined; };
  const columns: DetailColumn[] = [{ id: "template", label: "Template", status: "instance" }, ...view.boards.map((b): DetailColumn => ({ id: b.id, label: b.label, status: b.wired ? "câblé" : "non câblé" }))];
  const rows = FIELDS.map((field): DetailRow => {
    const tf = t[field];
    const sub = field === "model" ? idOf(tf.value) : field === "budget" ? [t.alert && `alerte ${usd(t.alert.value ?? 0)}`, t.total && `${usd(t.total.value ?? 0)} par carte`].filter(Boolean).join(" · ") || undefined : undefined;
    const first: DetailCell = { column: "template", kind: "template", text: valueText(field, tf.value), ...(sub ? { sub } : {}), caption: "instance", source: tf.source, marks: tf.applied ? [] : [NOT_APPLIED] };
    const cells = view.boards.map((b): DetailCell => {
      const on = atBoard(role, b);
      const f = on[field];
      // « non appliqué » : le cœur dit qu'aucun lancement n'applique ce champ (le skill, ou toute surcharge d'un board que rien ne lance). « sans effet » dit la
      // même chose en nommant la cause (le board n'est pas câblé) et la remplace : une surcharge ne porte pas les deux marques.
      const noEffect = f.state === "over" && !b.wired && field !== "skill";
      const marks = f.state === "na" ? [] : noEffect ? [NO_EFFECT] : f.applied ? [] : [NOT_APPLIED];
      if (field === "enabled") {
        const s = on.state;
        const special = s === "off" || s === "offInh" || s === "re";
        const kind: CellKind = s === "re" ? "re" : s === "off" || s === "offInh" ? "off" : f.state === "over" ? "over" : "inherit";
        return { column: b.id, kind, text: valueText(field, f.value), ...(special ? { glyph: stateGlyph(s) } : {}), caption: STATE_LABELS[special ? s : f.state === "over" ? "over" : "inherit"], source: f.source, marks };
      }
      if (f.state === "na") return { column: b.id, kind: "na", text: "—", caption: "sans objet", source: f.source, marks };
      return { column: b.id, kind: f.state, text: valueText(field, f.value), ...(field === "model" && idOf(f.value) ? { sub: idOf(f.value)! } : {}), caption: STATE_LABELS[f.state], source: f.source, marks };
    });
    return { field, label: FIELD_LABELS[field], cells: [first, ...cells] };
  });
  const meaning = view.boards.map((b) => {
    const s = atBoard(role, b).state;
    const text = b.faults.length ? "bloc roles invalide : aucune surcharge n'est lue."
      : s === "off" ? `Désactivé : ${key} ne se lance pas dans ce board, les autres champs n'y comptent plus${b.wired ? "." : ` (${NO_EFFECT_SHORT}).`}`
      : s === "offInh" ? `Désactivé par le template : ${key} ne se lance dans aucun board qui ne le réactive pas.`
      : s === "re" ? `Réactivé : ${key} se lance dans ce board, alors que le template le désactive${b.wired ? "." : ` (${NO_EFFECT_SHORT}).`}`
      : s === "over" ? overText(atBoard(role, b), b)
      : "Suit le template, aucun champ surchargé.";
    return { board: b.id, label: b.label, text };
  });
  return { key, dept: role.dept, model: modelText(t.model.value), columns, rows, meaning };
}

function overText(on: BoardRole, board: RolesBoardView): string {
  const names = (["model", "effort", "budget", "skill"] as const).filter((f) => on[f].state === "over").map((f) => FIELD_NAMES[f]);
  return `${plural(names.length, "champ surchargé", "champs surchargés")} (${names.join(", ")}), le reste est hérité du template.${board.file ? ` Modifié dans ${board.file}` : ""}`;
}

// Les onglets de Réglages › Instance (?s=), partagés par la sous-navigation, le fil d'Ariane et la page : un seul libellé, une seule décision
// « À venir ». L'URL ?s=profiles est gardée, seul le libellé de l'onglet a changé.
const TABS: Record<string, { label: string; to: string }> = {
  general: { label: "Général", to: "/instance" },
  skin: { label: "Apparence", to: "/instance?s=skin" },
  profiles: { label: "Rôles et modèles", to: "/instance?s=profiles" },
  ext: { label: "Extensions", to: "/instance?s=ext" },
};
export const settingsTab = (key: string) => TABS[key] ?? TABS.general!;   // un ?s= inconnu : l'onglet Général, comme avant

// Branché sur un vrai cœur, l'onglet ne montre que le réel : la capacité qu'il lit doit être annoncée (`provides`, jamais `unavailable`).
// L'apparence est un réglage local de la console. `generalError` : le cœur annonce `settings-read` mais n'a pas pu lire.
const CAPABILITY: Record<string, SettingsFeature> = { general: "settings-read", profiles: "roles-models", ext: "extensions-registry" };
export function soonFor(tab: string, live: boolean, provides: (capability: SettingsFeature) => boolean, generalError = false): boolean {
  if (!live || tab === "skin") return false;
  const cap = CAPABILITY[tab];
  if (!cap || !provides(cap)) return true;
  return tab === "general" && generalError;
}
