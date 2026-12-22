import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach, tick } from "../../../../../test/composable.ts";
import ServerRegion from "./ServerRegion.vue";

startEach(import.meta.url);

const server = (state: string, more: Record<string, unknown> = {}) => ({ name: "app", state, port: 0, started_at: "2026-11-09T10:00:00Z", up_at: "", until: "", why: "", code: null, tail: [], commit: "abc1234", path: "/panier", run: ["pnpm", "dev"], cwd: "", within: 60, ...more });
const props = { card: "1", type: "app", label: "L'application" };
const live = (card: number, type: string) => ({ card, title: `Carte ${card}`, type, label: type, state: "up", port: 5000, started_at: "", until: "", why: "" });

test("500:C1 off: the state, the recipe's command and « Lancer »; no link to a file", async () => {
  gateway.on("GET /api/cards/1/servers/app", server("off"));
  const { find, findAll, unmount } = await mount(ServerRegion, props);
  await settle();
  assert.match(find("[data-test=server-state]")!.textContent!, /arrêté/);
  assert.equal(find("[data-test=server-run]")!.textContent, "pnpm dev");
  assert.equal(find("[data-test=server-act]")!.textContent!.trim(), "Lancer");
  assert.equal(findAll("a.card-link").length, 0);
  assert.equal(findAll("figcaption").length, 0);
  unmount();
});

test("500:C2 « Lancer » posts, draws starting, then up with the address on the other host, the frame, and « Ouvrir dans un onglet » at the deposited path", async () => {
  let state = "off";
  gateway.on("GET /api/cards/1/servers/app", () => (state === "up" ? server("up", { port: 5173 }) : server(state)));
  gateway.on("POST /api/cards/1/servers/app", () => { state = "starting"; return server("starting", { port: 5173 }); });
  const { find, unmount } = await mount(ServerRegion, props);
  await settle();
  (find("[data-test=server-act]") as HTMLElement).click();
  await settle();
  assert.equal(gateway.to("POST /api/cards/1/servers/app").length, 1);
  assert.match(find("[data-test=server-state]")!.textContent!, /démarr/);
  state = "up";
  await tick(2000);
  assert.match(find("[data-test=server-state]")!.textContent!, /en ligne/);
  assert.equal(find("[data-test=server-where]")!.textContent, "localhost:5173");
  assert.equal(find("[data-test=server-frame]")!.getAttribute("src"), "http://localhost:5173/panier");
  assert.equal(find("[data-test=server-open]")!.getAttribute("href"), "http://localhost:5173/panier");
  unmount();
});

test("500:C3 « Arrêter » deletes and draws « arrêté » with « manuel »", async () => {
  gateway.on("GET /api/cards/1/servers/app", server("up", { port: 5173 }));
  gateway.on("DELETE /api/cards/1/servers/app", server("off", { why: "manual" }));
  const { find, unmount } = await mount(ServerRegion, props);
  await settle();
  assert.equal(find("[data-test=server-act]")!.textContent!.trim(), "Arrêter");
  (find("[data-test=server-act]") as HTMLElement).click();
  await settle();
  assert.equal(gateway.to("DELETE /api/cards/1/servers/app").length, 1);
  assert.match(find("[data-test=server-state]")!.textContent!, /arrêté/);
  assert.match(find("[data-test=server-stopped]")!.textContent!, /manuel/);
  unmount();
});

test("a launch refused at SERVERS draws the live servers, and ■ stops another card's", async () => {
  let lives = [live(171, "app"), live(176, "docs")];
  gateway.on("GET /api/cards/1/servers/app", server("off"));
  gateway.on("POST /api/cards/1/servers/app", () => { throw Object.assign(gateway.failure(409, "2/2 serveurs en cours", "SERVERS")); });
  gateway.on("GET /api/cards/servers", () => ({ servers: lives }));
  gateway.on("DELETE /api/cards/171/servers/app", () => { lives = lives.filter((s) => s.card !== 171); return server("off", { why: "manual" }); });
  const { find, findAll, unmount } = await mount(ServerRegion, props);
  await settle();
  (find("[data-test=server-act]") as HTMLElement).click();
  await settle();
  assert.equal(findAll("[data-test=server-full-card]").length, 2);
  (findAll("[data-test=server-full-stop]")[0] as HTMLElement).click();
  await settle();
  assert.equal(findAll("[data-test=server-full-card]").length, 1);
  unmount();
});

test("633:C6 « Copier » toasts « Copié », the next copy in its place; « Citer » emits the quotation", async () => {
  gateway.on("GET /api/cards/1/servers/app", server("failed", { why: "exit", code: 2, tail: ["Error: no module", "exit"] }));
  const { find, emitted, unmount } = await mount(ServerRegion, props);
  await settle();
  const written: string[] = [];   // not stubClipboard: its wait is a real timer, which the mocked clock of a region's test never fires
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: async (t: string) => { written.push(t); } } });
  (find("[data-test=server-copy]") as HTMLElement).click();
  await settle();
  assert.deepEqual(written, ["Error: no module\nexit"]);
  assert.deepEqual(nuxt.toasts.map((t) => t.title), ["Copié"]);
  (find("[data-test=server-copy]") as HTMLElement).click();
  await settle();
  assert.deepEqual(nuxt.toasts.map((t) => [t.title, t.open]), [["Copié", false], ["Copié", undefined]]);
  (find("[data-test=server-quote]") as HTMLElement).click();
  assert.deepEqual(emitted.quote, [["Le serveur ne démarre pas (exit 2) :\n    Error: no module\n    exit\n"]]);
  unmount();
});
