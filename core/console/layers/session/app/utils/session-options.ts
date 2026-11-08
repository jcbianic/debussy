// Les choix fermés de la création d'une session, et ce que la console en tire. Le modèle est un alias de Claude Code ; l'effort, son
// `--effort`. La valeur vide est « le défaut » : la passerelle applique alors celui de l'instance (modèle) ou celui de Claude (effort).
import type { NewSession, NewSessionRequest } from "./sessions";

export interface Choice { id: string; label: string; hint?: string }

export const MODELS: readonly Choice[] = [
  { id: "", label: "Défaut" },
  { id: "fable", label: "Fable", hint: "le plus capable" },
  { id: "opus", label: "Opus", hint: "raisonnement long" },
  { id: "sonnet", label: "Sonnet", hint: "le bon équilibre" },
  { id: "haiku", label: "Haiku", hint: "rapide et économe" },
];

export const EFFORTS: readonly Choice[] = [
  { id: "", label: "Défaut" },
  { id: "low", label: "Bas" },
  { id: "medium", label: "Moyen" },
  { id: "high", label: "Haut" },
  { id: "xhigh", label: "Très haut" },
  { id: "max", label: "Max" },
];

/** Ce que la passerelle reçoit : les champs sont rognés ; un nom vide reste vide, le service le génère. */
export const toRequest = (f: NewSession): NewSessionRequest => ({
  name: f.name.trim(), text: f.text.trim(),
  start: { cwd: f.cwd.trim(), model: f.model, effort: f.effort, role: f.role.trim(), thread: f.thread.trim() },
});

/** Seul le premier message est obligatoire. */
export const canStart = (f: NewSession) => !!f.text.trim();

/** « sonnet · high » : le modèle et, s'il a été choisi, l'effort. */
export const modelLabel = (s: { model: string; effort?: string }) => (s.effort ? `${s.model} · ${s.effort}` : s.model);

/** « Sonnet 5.5 » pour « claude-sonnet-5-5 » (une date finale, « -20251001 », se tait) : un identifiant que Claude Code annonce, lu comme
 * on le dit. Ce qui n'a pas cette forme (un alias, un ancien nom) reste tel quel. */
export const modelName = (id: string) => {
  const m = /^claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$/.exec(id);
  if (!m) return id;
  const [, family = "", major, minor] = m;
  return `${family.charAt(0).toUpperCase()}${family.slice(1)} ${minor ? `${major}.${minor}` : major}`;
};
