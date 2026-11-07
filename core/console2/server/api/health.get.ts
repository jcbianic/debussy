// Santé d'une release : elle tourne, et le cœur qu'elle sert répond (ou elle sert les données simulées).
export default defineEventHandler(async (event) => {
  const source = useRuntimeConfig(event).coreUrl ? "live" : "mock";
  let core = true;
  let reason: string | undefined;
  if (source === "live") {
    try {
      await Promise.race([getGateway().snapshot(), new Promise((_, ko) => setTimeout(() => ko(new Error("le cœur ne répond pas en 3 s")), 3000))]);
    } catch (error) {
      core = false;
      reason = (error as Error).message;
    }
  }
  return { ok: core, build: useRuntimeConfig(event).public.buildId, source, core, ...(reason ? { reason } : {}) };
});
