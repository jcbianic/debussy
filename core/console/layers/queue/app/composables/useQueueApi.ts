// The gateway's relay for the Queue brick: a function per route, no rule. The shapes are in utils/queue.ts.
import type { QueueCeilings, QueueJob, QueueOutput, SetQueueCeilings } from "../utils/queue.ts";

export const useQueueApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The jobs that wait or run and the last `history` that ended: the ledger alone, cheap. */
  jobs: (history: number) => gateway<QueueJob[]>("/api/queue/jobs", { query: { history } }),
  /** One job by its number: the ledger alone; for a job older than the list, which is read once. */
  job: (id: number) => gateway<QueueJob>(`/api/queue/jobs/${id}`),
  /** What a job wrote from byte `offset` on: a read of its file, when the job changed, not on every tick. */
  output: (id: number, offset?: number) => gateway<QueueOutput>(`/api/queue/jobs/${id}/output`, { query: offset === undefined ? {} : { offset } }),  // no offset: its end
  /** The instance's ceilings: the ledger alone, cheap; anyone reads, the Director sets (the next pass reads them, no restart). */
  ceilings: () => gateway<QueueCeilings>("/api/queue/ceilings"),
  setCeilings: (body: SetQueueCeilings) => gateway<QueueCeilings>("/api/queue/ceilings", { method: "PUT", body }),
  /** The Director holds the line (what runs goes on, what is asked waits) or lets it run again; the ceilings as they now are. */
  pause: () => gateway<QueueCeilings>("/api/queue/pause", { method: "POST" }),
  resume: () => gateway<QueueCeilings>("/api/queue/resume", { method: "POST" }),
  /** A waiting job never starts; a running one has its whole process group stopped. */
  cancel: (id: number) => gateway<QueueJob>(`/api/queue/jobs/${id}/cancel`, { method: "POST" }),
});
