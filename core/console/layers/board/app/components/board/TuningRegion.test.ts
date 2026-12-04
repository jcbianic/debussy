import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, reset } from "../../../../../test/nuxt.ts";
import TuningRegion from "./TuningRegion.vue";

const TUNED = {
  harness: "claude", harness_from: "agent", model: "opus", model_from: "agent", effort: "high", effort_from: "agent", cleared: [], unheld: [], agent_file: true,
  harnesses: [{ harness: "claude", name: "Claude Code", default: true, models: true, why: "" }, { harness: "vibe", name: "Mistral Vibe", default: false, models: false, why: "" }],
};
const UNHELD = [{ kind: "relief", name: "" }];
const wait = async (until: () => boolean) => { for (let i = 0; i < 40 && !until(); i++) await new Promise((r) => setTimeout(r, 10)); };
const open = (el: Element | null) => (el as HTMLElement).click();

test("353:C1 the region reads the defaults once and draws the closed fold with their summary; nothing is asked yet", async () => {
  reset();
  gateway.on("GET /api/cards/tuning", TUNED);
  const { find, emitted } = await mount(TuningRegion, { board: "flux", type: "" });
  await wait(() => !!find("[data-test=board-tuning-summary]"));
  assert.equal(find("[data-test=board-tuning-summary]")!.textContent, "Claude Code · Opus · Haut — défauts de l'agent");
  assert.equal(gateway.to("GET /api/cards/tuning").length, 1);
  assert.equal(emitted["update:tuning"], undefined);
});

test("353:C3 a choice is told to the page as the request; 353:C4 Vibe, then Claude again, gives Claude's choices back", async () => {
  reset();
  gateway.on("GET /api/cards/tuning", (call: { query?: Record<string, unknown> }) => (call.query?.harness === "vibe" ? { ...TUNED, harness: "vibe", harness_from: "asked", unheld: UNHELD } : TUNED));
  const { find, findAll, set, emitted } = await mount(TuningRegion, { board: "flux", type: "" });
  await wait(() => !!find("[aria-expanded]"));
  open(find("[aria-expanded]"));
  await set({});
  open(findAll("[data-test=board-tuning-model] button")[3]!);
  await set({});
  assert.deepEqual(emitted["update:tuning"]!.at(-1), [{ model: "sonnet" }]);
  open(findAll("[data-test=board-tuning-harness] button")[1]!);
  await wait(() => !!find("[data-test=board-tuning-unheld] li"));
  assert.deepEqual(emitted["update:tuning"]!.at(-1), [{ harness: "vibe" }]);
  assert.ok(find("[data-test=board-tuning-lock]"));
  open(findAll("[data-test=board-tuning-harness] button")[0]!);
  await set({});
  assert.deepEqual(emitted["update:tuning"]!.at(-1), [{ model: "sonnet" }]);
  assert.equal(find("[data-test=board-tuning-model-source]")!.textContent!.includes("choisi pour cette carte"), true);
});

test("the page emptying the tuning (the card is posted) empties the draft", async () => {
  reset();
  gateway.on("GET /api/cards/tuning", TUNED);
  const { find, findAll, set } = await mount(TuningRegion, { board: "flux", type: "", tuning: undefined });
  await wait(() => !!find("[aria-expanded]"));
  open(find("[aria-expanded]"));
  await set({});
  open(findAll("[data-test=board-tuning-model] button")[3]!);
  await set({ tuning: { model: "sonnet" } });
  await set({ tuning: undefined });
  assert.equal(find("[data-test=board-tuning-summary]")!.textContent, "Claude Code · Opus · Haut — défauts de l'agent");
});
