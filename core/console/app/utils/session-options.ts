// Les choix fermés de la création d'une session. Le modèle est un alias de Claude Code ; l'effort, son `--effort`.
// La valeur vide est « le défaut » : la passerelle applique alors celui de l'instance (modèle) ou celui de Claude (effort).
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

export interface NewSessionForm { name: string; text: string; cwd: string; model: string; effort: string; thread: string }
export const emptyForm = (): NewSessionForm => ({ name: "", text: "", cwd: "", model: "", effort: "", thread: "" });

/** Ce que la passerelle reçoit : le nom est rogné, et vide il est généré par le service. */
export const toRequest = (f: NewSessionForm): NewSessionForm => ({ ...f, name: f.name.trim(), text: f.text.trim(), cwd: f.cwd.trim(), thread: f.thread.trim() });
/** Seul le premier message est obligatoire. */
export const canStart = (f: NewSessionForm) => !!f.text.trim();

/** « sonnet · high » : le modèle et, s'il a été choisi, l'effort. */
export const modelLabel = (s: { model: string; effort?: string }) => (s.effort ? `${s.model} · ${s.effort}` : s.model);
