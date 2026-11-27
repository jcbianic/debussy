// What the console draws from a session's creation: the request, the labels. Its closed choices (`MODELS`, `EFFORTS`) are the shell's.
import type { NewSession, NewSessionRequest } from "./sessions";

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
