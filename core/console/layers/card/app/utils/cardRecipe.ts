// The provenance of an artifact a recipe produced (ADR 0099): where its job is read, an address and nothing more.

/** The page of the queue on job `n`: the Observabilité tab File, which opens that job's panel. */
export const cardJobPath = (n: number): string => `/observability/queue?job=${n}`;
