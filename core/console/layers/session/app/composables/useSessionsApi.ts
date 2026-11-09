// The gateway's relay for the Session brick: a function per route, no rule. The shapes are in utils/sessions.ts. Only the brick's
// other composables call it; the pages go through them.
import type { Detail, Listing, NewSessionRequest, SessionView, Told, Trace } from "../utils/sessions";
import type { Tree } from "../utils/sessionTree";

const at = (key: string) => `/api/sessions/${encodeURIComponent(key)}`;

export const useSessionsApi = () => ({
  /** A page of sessions (see utils/sessions.ts, toListQuery), its total and the gateway's capacity. */
  list: (query: Record<string, string | number | boolean> = {}) => $fetch<Listing>("/api/sessions", { query }),
  /** A session: its runs, its messages (light: the ledger only, read again and again). */
  detail: (key: string) => $fetch<Detail>(at(key), { query: { steps: 0 } }),
  /** What its runs did: what they said and their tools, the files changed, the context, the folder (dearer: read on demand). */
  trace: (key: string) => $fetch<Trace>(`${at(key)}/trace`),
  /** A session's family: its root, its sub-sessions, what was said. */
  tree: (key: string) => $fetch<Tree>(`${at(key)}/tree`),
  /** The title only; empty, it is cleared. */
  annotate: (key: string, title: string) => $fetch<SessionView>(`${at(key)}/annotate`, { method: "POST", body: { title } }),
  create: (body: NewSessionRequest) => $fetch<Told>("/api/sessions", { method: "POST", body }),
  tell: (key: string, text: string) => $fetch<Told>(`${at(key)}/messages`, { method: "POST", body: { text } }),
  /** Interrupts the live run; the session stays and a message wakes it. */
  stop: (key: string, reason = "") => $fetch(`${at(key)}/stop`, { method: "POST", body: { reason } }),
  /** Takes it out of the default lists and frees its name; it stays wakeable. */
  archive: (key: string, reason = "") => $fetch(`${at(key)}/archive`, { method: "POST", body: { reason } }),
});
