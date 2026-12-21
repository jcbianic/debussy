import type { NewSession, NewSessionRequest } from "./sessions";

export const toRequest = (f: NewSession): Omit<NewSessionRequest, "files"> => ({
  name: f.name.trim(), text: f.text.trim(),
  start: { cwd: f.cwd.trim(), model: f.model, effort: f.effort, role: f.role.trim(), thread: f.thread.trim() },
});

/** Only the first message is required; files alone are one. */
export const canStart = (f: NewSession) => !!f.text.trim() || f.files.length > 0;

export const modelLabel = (s: { model: string; effort?: string }) => (s.effort ? `${s.model} · ${s.effort}` : s.model);

export const sessionModel = (s: { model: string; effort?: string; harness?: string }, notDeclared: string) => (s.harness === "vibe" ? notDeclared : modelLabel(s));
