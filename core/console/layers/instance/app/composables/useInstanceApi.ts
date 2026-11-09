// The gateway's relay for the instance: a function per route, no rule. The shapes are in utils/instance.ts.
import type { About, Instance, InstanceTold, ProductCheck, UpdateCheck, Upkeep } from "../utils/instance";

export const useInstanceApi = () => ({
  about: () => $fetch<About>("/api/instance"),
  /** The last check of the updates (the gateway checks on its own, at start then every 6 h); `fresh`: a check now, which
   * queries Debussy's repository (a few seconds). */
  update: (fresh = false) => $fetch<UpdateCheck>("/api/instance/update", { query: fresh ? { fresh: true } : {} }),
  /** The upkeep: its sessions, its definition, the restart, the pause, and what waits for the Director (computed by the domain). */
  upkeep: () => $fetch<Upkeep>("/api/instance/upkeep"),
  /** Does the Product answer? Checked now (a few seconds): read as the page opens and on demand, never on a tick. */
  product: () => $fetch<ProductCheck>("/api/instance/product"),
  /** A new session of the instance: its brief, then the text (which may be empty). */
  start: (text: string) => $fetch<InstanceTold>("/api/instance/sessions", { method: "POST", body: { text } }),
  restart: () => $fetch<{ asked_at: string }>("/api/instance/restart", { method: "POST" }),
  /** A new icon, the image as the body: written in the instance's folder and named in its definition, as the file now says it. */
  setIcon: (image: Blob) =>
    $fetch<Instance>("/api/instance/icon", { method: "PUT", body: image, headers: { "content-type": image.type || "application/octet-stream" } }),
  /** Update Debussy (the Director alone): the `debussy start` that runs pulls its checkout, syncs again, and runs again on the new
   * code. */
  apply: () => $fetch<{ asked_at: string }>("/api/instance/update", { method: "POST" }),
});
