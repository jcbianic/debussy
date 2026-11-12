// The Queue brick's pure model in the console: the shape the gateway returns (GET /queue/jobs) and the words of a job's state. The states
// and their order are the brick's; this only words them. Without Vue or Nuxt; tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";

/** A job: who asked for a command, when it was asked, started and ended, how it ended. */
export type QueueJob = Schemas["JobView"];
export type QueueState = QueueJob["state"];

const STATE_WORDS: Record<QueueState, string> = {
  queued: "en attente",
  running: "en cours",
  done: "terminé",
  cancelled: "annulé",
  expired: "délai dépassé",
};

/** What a person reads for a job's state. */
export const queueStateWords = (state: QueueState): string => STATE_WORDS[state];
