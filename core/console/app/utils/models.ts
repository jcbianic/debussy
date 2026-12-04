// The closed choices of a model and an effort, and how an id is read: the session's creation and an agent's settings share them. The model
// is a Claude Code alias; the effort, its `--effort`. The empty value is « the default »: Debussy then applies the instance's (model) or
// Claude's (effort).
import { tk, type MessageKey } from "./i18n.ts";

export interface Choice { id: string; label: MessageKey; hint?: MessageKey }

export const MODELS: readonly Choice[] = [
  { id: "", label: tk("shell.model.default") },
  { id: "fable", label: tk("shell.model.fable"), hint: tk("shell.model.fableHint") },
  { id: "opus", label: tk("shell.model.opus"), hint: tk("shell.model.opusHint") },
  { id: "sonnet", label: tk("shell.model.sonnet"), hint: tk("shell.model.sonnetHint") },
  { id: "haiku", label: tk("shell.model.haiku"), hint: tk("shell.model.haikuHint") },
];

export const EFFORTS: readonly Choice[] = [
  { id: "", label: tk("shell.effort.default") },
  { id: "low", label: tk("shell.effort.low") },
  { id: "medium", label: tk("shell.effort.medium") },
  { id: "high", label: tk("shell.effort.high") },
  { id: "xhigh", label: tk("shell.effort.xhigh") },
  { id: "max", label: tk("shell.effort.max") },
];

/** « Sonnet 5.5 » for « claude-sonnet-5-5 » (a final date, « -20251001 », is dropped): an identifier Claude Code announces, read as one
 * says it. What does not have this shape (an alias, an old name) stays as it is. */
export const modelName = (id: string) => {
  const m = /^claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$/.exec(id);
  if (!m) return id;
  const [, family = "", major, minor] = m;
  return `${family.charAt(0).toUpperCase()}${family.slice(1)} ${minor ? `${major}.${minor}` : major}`;
};

/** The efforts as `BaseSegmented` draws them: the default plain, each other with its gauge `level` (one to five) and its words as hint. `say` reads a key in the reader's language. */
export const effortSegments = (say: (key: MessageKey) => string) =>
  EFFORTS.map((e, i) => ({ id: e.id, label: say(e.label), ...(i ? { level: i as 1 | 2 | 3 | 4 | 5, hint: say(e.label) } : {}) }));

/** A model as a person reads it: a model of the list by its label, any other (an id Claude Code announces, one a file writes) as `modelName` says it. */
export const modelChoiceLabel = (id: string, say: (key: MessageKey) => string) => {
  const listed = MODELS.find((m) => m.id === id);
  return listed ? say(listed.label) : modelName(id);
};
