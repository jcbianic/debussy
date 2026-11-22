// The closed choices of a session's creation, and what the console draws from them. The model is a Claude Code alias; the effort, its
// `--effort`. The empty value is « the default »: the gateway then applies the instance's (model) or Claude's (effort).
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { NewSession, NewSessionRequest } from "./sessions";

export interface Choice { id: string; label: MessageKey; hint?: MessageKey }

export const MODELS: readonly Choice[] = [
  { id: "", label: tk("session.model.default") },
  { id: "fable", label: tk("session.model.fable"), hint: tk("session.model.fableHint") },
  { id: "opus", label: tk("session.model.opus"), hint: tk("session.model.opusHint") },
  { id: "sonnet", label: tk("session.model.sonnet"), hint: tk("session.model.sonnetHint") },
  { id: "haiku", label: tk("session.model.haiku"), hint: tk("session.model.haikuHint") },
];

export const EFFORTS: readonly Choice[] = [
  { id: "", label: tk("session.effort.default") },
  { id: "low", label: tk("session.effort.low") },
  { id: "medium", label: tk("session.effort.medium") },
  { id: "high", label: tk("session.effort.high") },
  { id: "xhigh", label: tk("session.effort.xhigh") },
  { id: "max", label: tk("session.effort.max") },
];

/** What the gateway receives: the fields are trimmed; an empty name stays empty, the service generates it. */
export const toRequest = (f: NewSession): Omit<NewSessionRequest, "files"> => ({   // its files go as uploads (`useSessionsApi`)
  name: f.name.trim(), text: f.text.trim(),
  start: { cwd: f.cwd.trim(), model: f.model, effort: f.effort, role: f.role.trim(), thread: f.thread.trim() },
});

/** Only the first message is required; files alone are one. */
export const canStart = (f: NewSession) => !!f.text.trim() || f.files.length > 0;

/** « sonnet · high »: the model and, if it was chosen, the effort. */
export const modelLabel = (s: { model: string; effort?: string }) => (s.effort ? `${s.model} · ${s.effort}` : s.model);

/** What a session's model reads: `modelLabel`, or `notDeclared` for a harness that declares none (Vibe: the core's default, « sonnet »,
 * is Claude's, not its own). */
export const sessionModel = (s: { model: string; effort?: string; harness?: string }, notDeclared: string) => (s.harness === "vibe" ? notDeclared : modelLabel(s));

/** « Sonnet 5.5 » for « claude-sonnet-5-5 » (a final date, « -20251001 », is dropped): an identifier Claude Code announces, read as one
 * says it. What does not have this shape (an alias, an old name) stays as it is. */
export const modelName = (id: string) => {
  const m = /^claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?$/.exec(id);
  if (!m) return id;
  const [, family = "", major, minor] = m;
  return `${family.charAt(0).toUpperCase()}${family.slice(1)} ${minor ? `${major}.${minor}` : major}`;
};
