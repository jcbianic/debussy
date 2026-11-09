// The gateway's relay for the instance: a function per route, no rule. The shapes are in utils/instance.ts.
import type { About, InstanceTold, UpdateCheck, Upkeep } from "../utils/instance";

export const useInstanceApi = () => ({
  about: () => $fetch<About>("/api/instance"),
  /** The last check of the updates (the gateway checks on its own, at start then every 6 h); `fresh`: a check now, which
   * queries Debussy's repository (a few seconds). */
  update: (fresh = false) => $fetch<UpdateCheck>("/api/instance/update", { query: fresh ? { fresh: true } : {} }),
  upkeep: () => $fetch<Upkeep>("/api/instance/upkeep"),
  /** To the instance's session; the first time, it is started with its brief (the text may then be empty). */
  tell: (text: string) => $fetch<InstanceTold>("/api/instance/session", { method: "POST", body: { text } }),
  restart: () => $fetch<{ asked_at: string }>("/api/instance/restart", { method: "POST" }),
  /** Update Debussy (the Director alone): the `debussy start` that runs pulls its checkout, syncs again, and runs again on the new
   * code. */
  apply: () => $fetch<{ asked_at: string }>("/api/instance/update", { method: "POST" }),
});
