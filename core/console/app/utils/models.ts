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

export const modelName = (id: string) => {
  const m = /^claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$/.exec(id);
  if (!m) return id;
  const [, family = "", major, minor] = m;
  return `${family.charAt(0).toUpperCase()}${family.slice(1)} ${minor ? `${major}.${minor}` : major}`;
};

export const effortSegments = (say: (key: MessageKey) => string) =>
  EFFORTS.map((e, i) => ({ id: e.id, label: say(e.label), ...(i ? { level: i as 1 | 2 | 3 | 4 | 5, hint: say(e.label) } : {}) }));

export const modelChoiceLabel = (id: string, say: (key: MessageKey) => string) => {
  const listed = MODELS.find((m) => m.id === id);
  return listed ? say(listed.label) : modelName(id);
};
