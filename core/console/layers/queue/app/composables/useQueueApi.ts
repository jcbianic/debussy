import type { QueueCeilings, QueueJob, QueueOutput, SetQueueCeilings } from "../utils/queue.ts";

export const useQueueApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  jobs: (history: number) => gateway<QueueJob[]>("/api/queue/jobs", { query: { history } }),
  job: (id: number) => gateway<QueueJob>(`/api/queue/jobs/${id}`),
  /** What a job wrote from byte `offset` on: a read of its file, when the job changed, not on every tick. */
  output: (id: number, offset?: number) => gateway<QueueOutput>(`/api/queue/jobs/${id}/output`, { query: offset === undefined ? {} : { offset } }),
  ceilings: () => gateway<QueueCeilings>("/api/queue/ceilings"),
  setCeilings: (body: SetQueueCeilings) => gateway<QueueCeilings>("/api/queue/ceilings", { method: "PUT", body }),
  pause: () => gateway<QueueCeilings>("/api/queue/pause", { method: "POST" }),
  resume: () => gateway<QueueCeilings>("/api/queue/resume", { method: "POST" }),
  /** A waiting job never starts; a running one has its whole process group stopped. */
  cancel: (id: number) => gateway<QueueJob>(`/api/queue/jobs/${id}/cancel`, { method: "POST" }),
});
