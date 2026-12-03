// What a session is doing now, as its owner draws it. Without Vue or Nuxt: tested by `pnpm test`.
import type { Detail } from "./sessions";

/** The run of a session at work or failed: its duration, the last step of its trace (`steps=1`) and, when it failed, why (the engine's word, else the run's result), from the session read. */
export function sessionRunOf(run: Detail | null | undefined, now: number): { duration: string; step: { kind: string; text: string } | null; error: string } | null {
  const last = run?.runs.at(-1);
  if (!last) return null;
  const s = Math.max(0, Math.floor((now - Date.parse(last.started_at)) / 1000));
  return { duration: `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`, step: run?.steps.at(-1) ?? null, error: run?.session.failure || last.result };
}
