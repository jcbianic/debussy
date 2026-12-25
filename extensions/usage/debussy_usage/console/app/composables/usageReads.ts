// What the page reads, written once: the page holds it for the window chosen, and declares it for the one it opens on (its meta's `reads`): the server asks it as soon as it knows the page,
// the browser as soon as the reader goes there.
export const usageReads = (api = useUsageApi()) => ({
  key: (days: string) => `usage-digest-${days}`,
  /** The digest of the last `days` days, or of a single one where fewer are kept: the gateway refuses it (422). */
  digest: (days: string) => api.digest(Number(days)).catch((e) => { if ((e as { statusCode?: number }).statusCode === 422) return api.digest(1); throw e; }),
});
