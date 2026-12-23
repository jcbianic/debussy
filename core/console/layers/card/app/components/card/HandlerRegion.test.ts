import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { detail } from "../../../test/fixtures.ts";
import HandlerRegion from "./HandlerRegion.vue";

startEach(import.meta.url);

const open = async (shape: "relaunch" | "start") => {
  gateway.on("GET /api/cards/1", detail());
  const mounted = await mount(HandlerRegion, { card: "1", shape });
  await settle();
  return mounted;
};

test("« Relancer » asks the handler to go on, by the board's own route; held back, the card says why (UX 57)", async () => {
  gateway.on("POST /api/cards/1/relaunch", { outcome: "held", why: "la file est en pause", session: "", name: "" });
  const { find, unmount } = await open("relaunch");
  const button = find("[data-test=card-relaunch]") as HTMLButtonElement;
  assert.equal(button.textContent!.trim(), "Relancer");
  button.click();
  await settle();
  assert.equal(gateway.to("POST /api/cards/1/relaunch").length, 1);
  assert.equal(find("[data-test=card-relaunch-held]")!.textContent, "la file est en pause");
  unmount();
});

test("a card none of whose handlers was born is started, and has none to relieve (UX 57)", async () => {
  const { find, unmount } = await open("start");
  assert.equal(find("[data-test=card-relaunch]")!.textContent!.trim(), "Démarrer");
  assert.equal(find("[data-test=card-relieve]"), null);
  unmount();
});

test("a refusal says its why under the gesture (UX 57)", async () => {
  gateway.on("POST /api/cards/1/relaunch", () => { throw gateway.failure(409, "la carte est gelée"); });
  const { find, unmount } = await open("relaunch");
  (find("[data-test=card-relaunch]") as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=card-relaunch-failure]")!.textContent!, /gelée/);
  unmount();
});
