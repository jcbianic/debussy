// The gateway's relay for the Session brick: a function per route, no rule. The shapes are in utils/sessions.ts. Only the brick's
// other composables call it; the pages go through them.
import type { Ceilings, Detail, Listing, NewSessionRequest, RunnerView, SessionView, SetCeilings, Told, Trace, Verbatim } from "../utils/sessions";
import type { Tree } from "../utils/sessionTree";

const at = (key: string) => `/api/sessions/${encodeURIComponent(key)}`;

export const useSessionsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** A page of sessions (see utils/sessions.ts, toListQuery), its total and the gateway's capacity. */
  list: (query: Record<string, string | number | boolean> = {}) => gateway<Listing>("/api/sessions", { query }),
  /** The ceilings on the runs at once (the cap, where it comes from, its bounds): the ledger only, read again and again. */
  ceilings: () => gateway<Ceilings>("/api/sessions/ceilings"),
  /** Sets the cap, or hands it back to the environment's (`reset_cap`). The Director alone. */
  setCeilings: (body: SetCeilings) => gateway<Ceilings>("/api/sessions/ceilings", { method: "PUT", body }),
  /** The runners of the register, the Hub's first: where each was last heard (reads files: outside the ledger). */
  runners: () => gateway<RunnerView[]>("/api/runners"),
  /** A session: its runs, its messages (light: the ledger only, read again and again). */
  detail: (key: string) => gateway<Detail>(at(key), { query: { steps: 0 } }),
  /** A session with the last step of its latest run (`steps=1`): what its owner shows of it now, read when its runs change. */
  glimpse: (key: string) => gateway<Detail>(at(key), { query: { steps: 1 } }),
  /** What its runs did: what they said and their tools, the files changed, the context, the folder (dearer: read on demand). */
  trace: (key: string) => gateway<Trace>(`${at(key)}/trace`),
  /** The whole of one step of one run (its input and output, or what it said), read again from the stream: on a click, never in a loop. */
  verbatim: (key: string, run: number, step: number) => gateway<Verbatim>(`${at(key)}/verbatim`, { query: { run, step } }),
  /** A session's family: its root, its sub-sessions, what was said. */
  tree: (key: string) => gateway<Tree>(`${at(key)}/tree`),
  /** The title only; empty, it is cleared. */
  annotate: (key: string, title: string) => gateway<SessionView>(`${at(key)}/annotate`, { method: "POST", body: { title } }),
  create: async (body: Omit<NewSessionRequest, "files">, files: File[] = []) => gateway<Told>("/api/sessions", { method: "POST", body: { ...body, ...(files.length ? { files: await Promise.all(files.map(toUpload)) } : {}) } }),
  tell: (key: string, text: string, files: { name: string; data: string }[] = []) => gateway<Told>(`${at(key)}/messages`, { method: "POST", body: { text, files } }),
  /** Interrupts the live run; the session stays and a message wakes it. */
  stop: (key: string, reason = "") => gateway(`${at(key)}/stop`, { method: "POST", body: { reason } }),
  /** Takes it out of the default lists and frees its name; it stays wakeable. */
  archive: (key: string, reason = "") => gateway(`${at(key)}/archive`, { method: "POST", body: { reason } }),
});
