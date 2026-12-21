import type { Ceilings, Detail, Listing, NewSessionRequest, RunnerView, SessionView, SetCeilings, Told, Trace, Verbatim } from "../utils/sessions";
import type { Tree } from "../utils/sessionTree";

const at = (key: string) => `/api/sessions/${encodeURIComponent(key)}`;

export const useSessionsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  list: (query: Record<string, string | number | boolean> = {}) => gateway<Listing>("/api/sessions", { query }),
  /** The ceilings on the runs at once (the cap, where it comes from, its bounds): the ledger only, read again and again. */
  ceilings: () => gateway<Ceilings>("/api/sessions/ceilings"),
  setCeilings: (body: SetCeilings) => gateway<Ceilings>("/api/sessions/ceilings", { method: "PUT", body }),
  runners: () => gateway<RunnerView[]>("/api/runners"),
  /** A session: its runs, its messages (light: the ledger only, read again and again). */
  detail: (key: string) => gateway<Detail>(at(key), { query: { steps: 0 } }),
  glimpse: (key: string) => gateway<Detail>(at(key), { query: { steps: 1 } }),
  trace: (key: string) => gateway<Trace>(`${at(key)}/trace`),
  /** The whole of one step of one run (its input and output, or what it said), read again from the stream: on a click, never in a loop. */
  verbatim: (key: string, run: number, step: number) => gateway<Verbatim>(`${at(key)}/verbatim`, { query: { run, step } }),
  tree: (key: string) => gateway<Tree>(`${at(key)}/tree`),
  /** The title only; empty, it is cleared. */
  annotate: (key: string, title: string) => gateway<SessionView>(`${at(key)}/annotate`, { method: "POST", body: { title } }),
  create: async (body: Omit<NewSessionRequest, "files">, files: File[] = []) => gateway<Told>("/api/sessions", { method: "POST", body: { ...body, ...(files.length ? { files: await Promise.all(files.map(toUpload)) } : {}) } }),
  tell: (key: string, text: string, files: { name: string; data: string }[] = []) => gateway<Told>(`${at(key)}/messages`, { method: "POST", body: { text, files } }),
  stop: (key: string, reason = "") => gateway(`${at(key)}/stop`, { method: "POST", body: { reason } }),
  archive: (key: string, reason = "") => gateway(`${at(key)}/archive`, { method: "POST", body: { reason } }),
});
