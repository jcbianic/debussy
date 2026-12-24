import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { QueueCeilings } from "../../utils/queue.ts";
import Rail from "./Rail.vue";

const ceilings = (over: Partial<QueueCeilings> = {}): QueueCeilings => ({
  cap: 2, cap_source: "default", cap_min: 1, cap_max: 8, timeout_s: 1800, timeout_source: "default", timeout_min: 60, timeout_max: 86400, hold_at: "bad", hold_at_source: "default", mem_mib: 4096, mem_source: "default", mem_min_mib: 64, mem_max_mib: 1048576, paused_at: null, ...over,
});
const base = { ceilings: ceilings(), busy: false, failure: "" };
const click = (n: Element | null) => (n as HTMLElement).click();

test("the cap is set one at a time within the gateway's bounds, and says where it comes from", async () => {
  const { find, emitted, set } = await mount(Rail, base);
  assert.equal(find("[data-test=queue-cap]")!.textContent, "2");
  assert.equal(find("[data-test=queue-cap-source]")!.textContent, "valeur par défaut");
  click(find("[data-test=queue-cap-more]"));
  click(find("[data-test=queue-cap-less]"));
  assert.deepEqual(emitted.set, [[{ cap: 3 }], [{ cap: 1 }]]);
  await set({ ceilings: ceilings({ cap: 1 }) });
  assert.equal(find("[data-test=queue-cap-less]")!.hasAttribute("disabled"), true);
  await set({ ceilings: ceilings({ cap: 8 }) });
  assert.equal(find("[data-test=queue-cap-more]")!.hasAttribute("disabled"), true);
});

test("the timeout is typed in minutes and sent in seconds, only when it is within the bounds and not the one already there", async () => {
  const { find, emitted } = await mount(Rail, base);
  const field = find("[data-test=queue-timeout]") as HTMLInputElement;
  assert.equal(field.value, "30");
  assert.equal(find("[data-test=queue-timeout-apply]")!.hasAttribute("disabled"), true);
  field.value = "45";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  assert.equal(find("[data-test=queue-timeout-apply]")!.hasAttribute("disabled"), false);
  click(find("[data-test=queue-timeout-apply]"));
  assert.deepEqual(emitted.set, [[{ timeout_s: 2700 }]]);
  field.value = "0";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  assert.equal(find("[data-test=queue-timeout-apply]")!.hasAttribute("disabled"), true);
  field.value = "1500";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  assert.equal(find("[data-test=queue-timeout-apply]")!.hasAttribute("disabled"), true);
});

test("the level that holds the line is one of two, chosen as joined buttons", async () => {
  const { find, findAll, emitted } = await mount(Rail, base);
  const [bad, warn] = findAll("[data-test=queue-hold] button");
  assert.equal(bad!.getAttribute("aria-pressed"), "true");
  click(warn!);
  assert.deepEqual(emitted.set, [[{ hold_at: "warn" }]]);
  assert.equal(find("[data-test=queue-hold-source]")!.textContent, "valeur par défaut");
});

test("a line the environment lets no load hold presses neither level, and says where that comes from", async () => {
  const { find, findAll } = await mount(Rail, { ...base, ceilings: ceilings({ hold_at: "never", hold_at_source: "env" }) });
  assert.deepEqual(findAll("[data-test=queue-hold] button").map((b) => b.getAttribute("aria-pressed")), ["false", "false"]);
  assert.match(find("[data-test=queue-hold-source]")!.textContent!, /environnement/);
});

test("what was set here can be handed back to the environment's, and what was not has no such button", async () => {
  const { find, emitted, set } = await mount(Rail, base);
  assert.equal(find("[data-test=queue-cap-reset]"), null);
  assert.equal(find("[data-test=queue-mem-reset]"), null);
  await set({ ceilings: ceilings({ cap_source: "ledger", timeout_source: "ledger", hold_at_source: "ledger", mem_source: "ledger" }) });
  click(find("[data-test=queue-cap-reset]"));
  click(find("[data-test=queue-timeout-reset]"));
  click(find("[data-test=queue-hold-reset]"));
  click(find("[data-test=queue-mem-reset]"));
  assert.deepEqual(emitted.reset, [[["cap"]], [["timeout"]], [["hold_at"]], [["mem"]]]);
  assert.match(find("[data-test=queue-cap-source]")!.textContent!, /réglé ici/);
});

test("the memory of a job is typed in Gio and sent in MiB, only within the bounds and not the one already there; 0 is no limit", async () => {
  const { find, emitted } = await mount(Rail, base);
  const field = find("[data-test=queue-mem]") as HTMLInputElement;
  const apply = () => find("[data-test=queue-mem-apply]")!.hasAttribute("disabled");
  const type = async (v: string) => { field.value = v; field.dispatchEvent(new Event("input")); await nextTick(); };
  assert.equal(field.value, "4");
  assert.equal(apply(), true);
  assert.match(find("[data-test=queue-mem-source]")!.textContent!, /0 : sans limite/);
  await type("8");
  assert.equal(apply(), false);
  click(find("[data-test=queue-mem-apply]"));
  assert.deepEqual(emitted.set, [[{ mem_mib: 8192 }]]);
  await type("0.5");
  click(find("[data-test=queue-mem-apply]"));
  assert.deepEqual(emitted.set[1], [{ mem_mib: 512 }]);
  await type("0");
  assert.equal(apply(), false);
  click(find("[data-test=queue-mem-apply]"));
  assert.deepEqual(emitted.set[2], [{ mem_mib: 0 }]);
  await type("0.03");
  assert.equal(apply(), true);
  await type("1025");
  assert.equal(apply(), true);
  await type("");
  assert.equal(apply(), true);
});

test("the memory in force is said rounded, with what the default is, and the field holds two decimals without offering to set them", async () => {
  const mem = ceilings({ mem_mib: 4021 });
  const { find, set } = await mount(Rail, { ...base, ceilings: mem });
  const now = () => find("[data-test=queue-mem-now]")!.textContent;
  assert.equal(now(), "3,93 Gio (par défaut : ¼ de la mémoire)");
  assert.equal((find("[data-test=queue-mem]") as HTMLInputElement).value, "3.93");
  assert.equal(find("[data-test=queue-mem-apply]")!.hasAttribute("disabled"), true);
  await set({ ceilings: ceilings({ mem_mib: 0, mem_source: "ledger" }) });
  assert.equal(now(), "sans limite (réglé ici)");
  await inLanguage("en", async () => {
    const en = await mount(Rail, { ...base, ceilings: mem });
    assert.equal(en.find("[data-test=queue-mem-now]")!.textContent, "3.93 GiB (default: ¼ of the memory)");
  });
});

test("the levels that hold the line are said in words, never by the machine's keys", async () => {
  const words = async () => (await mount(Rail, base)).findAll("[data-test=queue-hold] button").map((b) => b.textContent);
  assert.deepEqual(await words(), ["Quand la machine sature", "Dès qu'elle est chargée"]);
  await inLanguage("en", async () => assert.deepEqual(await words(), ["When the machine is saturated", "As soon as it is loaded"]));
});

test("a memory ceiling of no limit shows 0 in the field", async () => {
  const { find } = await mount(Rail, { ...base, ceilings: ceilings({ mem_mib: 0, mem_source: "ledger" }) });
  assert.equal((find("[data-test=queue-mem]") as HTMLInputElement).value, "0");
});

test("a refusal is shown, and with no reading the rail says it cannot read", async () => {
  const { find, set } = await mount(Rail, { ...base, failure: "le plafond de la file va de 1 à 8, pas 9" });
  assert.match(find("[data-test=queue-ceilings-failure]")!.textContent!, /va de 1 à 8/);
  await set({ ceilings: null });
  assert.match(find("[data-test=queue-ceilings-none]")!.textContent!, /ne se lisent pas/);
  assert.equal(find("[data-test=queue-cap]"), null);
});
