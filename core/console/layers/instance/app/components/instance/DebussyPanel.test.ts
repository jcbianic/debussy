import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { UpdateCheck } from "../../utils/instance.ts";
import DebussyPanel from "./DebussyPanel.vue";

const NOW = Date.parse("2026-11-08T12:00:00Z");
const behind: UpdateCheck = { by: "tag", channel: "stable", running: "0.1.0", latest: "0.2.0", behind: ["0.2.0"], up_to_date: false, source: "/up", checked_at: "2026-11-08T10:00:00Z" };
const props = (o: Record<string, unknown> = {}) => ({
  update: behind, checking: false, checkError: "", phase: null, clock: () => NOW, updatable: true, applying: false, updating: false, applyError: "", versions: [], ...o,
});

test("the track of versions, the verdict and when it was checked", async () => {
  const { find, findAll } = await mount(DebussyPanel, props());
  assert.deepEqual(findAll(".instance-track li").map((li) => [li.textContent, li.getAttribute("data-at")]), [["0.1.0", "running"], ["0.2.0", "behind"]]);
  assert.equal(find("[data-test=verdict]")!.textContent, "1 version en retard : 0.2.0.");
  assert.match(find(".instance-panel__hint")!.textContent!, /Vérifié il y a 2 h/);
  assert.equal(find(".pill")!.textContent, "en retard");
});

test("how the last restart went", async () => {
  const phase = { state: "failed", kind: "update", asked_at: "2026-11-08T11:58:00Z", done_at: "2026-11-08T11:59:30Z", why: "not a fast-forward", debussy: "0.1.0", target: "", stage: "", pin: "" };
  const { find } = await mount(DebussyPanel, props({ phase }));
  assert.equal(find("[data-test=last-restart]")!.textContent, "Mise à jour échouée à l'instant : not a fast-forward");
  assert.equal(find("[data-test=last-restart]")!.getAttribute("data-tone"), "bad");
});

test("check now; update, from a checkout, in two steps", async () => {
  const { find, emitted } = await mount(DebussyPanel, props());
  (find("[data-test=check]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.check, [[]]);
  (find("[data-test=apply]") as HTMLButtonElement).click();
  await Promise.resolve();
  (find("[data-test=apply-confirm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.apply, [[]]);
});

test("an installed Debussy chooses its version and the panel hands it over", async () => {
  const { find, emitted } = await mount(DebussyPanel, props({ versions: ["0.2.0"] }));
  (find("[data-test=apply]") as HTMLButtonElement).click();
  await Promise.resolve();
  (find("[data-test=apply-confirm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.apply, [["0.2.0"]]);
});

test("while the last check is read, its lines keep their place", async () => {
  const { findAll, set } = await mount(DebussyPanel, props({ update: undefined }));
  const place = () => findAll("[data-test=updates] > *, .instance-panel__head > *").map((e) => e.className.split(" ")[0]);
  const before = place();
  assert.deepEqual(findAll(".instance-panel__text, .instance-panel__hint, .pill").map((e) => e.textContent), ["…", "…", "…"]);
  await set({ update: behind });
  assert.deepEqual(place(), before);
});

test("bare, or not checked: no update here, no verdict", async () => {
  const { find } = await mount(DebussyPanel, props({ updatable: false, update: null }));
  assert.equal(find("[data-test=apply]"), null);
  assert.equal(find("[data-test=verdict]"), null);
  assert.equal(find(".instance-track"), null);
});
