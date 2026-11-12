// The gateway's relay for the Queue brick: a function per route, no rule. The shapes are in utils/queue.ts.
import type { QueueJob } from "../utils/queue.ts";

export const useQueueApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  jobs: () => gateway<QueueJob[]>("/api/queue/jobs"),
});
