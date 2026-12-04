import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { StrictPlan } from "../../utils/agentConnectors.ts";
import StrictDialog from "./StrictDialog.vue";

const plan = {
  account: 23, never_called: 18, lost: 20, used: 2,
  keeps: [{ server: "github", ok: 32, ko: 0, called: true, kept: true, absent: [] }, { server: "linear", ok: 5, ko: 0, called: true, kept: true, absent: [] }, { server: "sentry", ok: 0, ko: 0, called: false, kept: false, absent: ["SENTRY_AUTH_TOKEN"] }],
  loses: [{ server: "notion", ok: 14, ko: 0, to_define: false }, { server: "playwright", ok: 8, ko: 0, to_define: true }],
} as StrictPlan;
const props = { open: true, agent: "Bach", plan, asked: ["github"], picked: ["github", "linear"] };

test("the figures come first: the account's, those kept, those lost and those lost that served", async () => {
  const { find } = await mount(StrictDialog, props);
  assert.equal(find("[data-test=strict-figures] b")!.textContent, "23 du compte → 2 de mcp.toml");
  assert.match(find("[data-test=strict-lost]")!.textContent!, /20 perdus, dont 2 qui ont servi en 30 j/);
  assert.equal(find("[data-test=strict-lost]")!.getAttribute("data-tone"), "bad");
});

test("the asked server is locked, those called are ticked, the others free; the absent variable is named", async () => {
  const { findAll } = await mount(StrictDialog, props);
  const rows = findAll("[data-test=strict-keep-row]");
  const box = (i: number) => rows[i]!.querySelector("input") as HTMLInputElement;
  assert.deepEqual(rows.map((_, i) => [box(i).checked, box(i).disabled]), [[true, true], [true, false], [false, false]]);
  assert.match(rows[0]!.textContent!, /demandé/);
  assert.match(rows[1]!.textContent!, /prérempli/);
  assert.match(rows[2]!.textContent!, /SENTRY_AUTH_TOKEN absente/);
});

test("what is lost lists the account's, those to define say so, and those never called are a count", async () => {
  const { find, findAll } = await mount(StrictDialog, props);
  assert.match(findAll("[data-test=strict-lose-row]").map((r) => r.textContent).join("|"), /notion[\s\S]*14 appels\|[\s\S]*playwright[\s\S]*à définir/);
  assert.match(find("[data-test=strict-never]")!.textContent!, /\+ 18 jamais appelés/);
});

test("the button names the act and the number, and focus starts on Annuler", async () => {
  const { find } = await mount(StrictDialog, props);
  assert.match(find("[data-test=strict-go]")!.textContent!, /Passer en strict · 2 serveurs/);
  assert.ok(find("[data-test=strict-cancel]")!.hasAttribute("data-autofocus"));
});

test("ticking a server keeps it (the picked list is the parent's), confirming emits, cancelling closes without confirming", async () => {
  const { find, findAll, emitted } = await mount(StrictDialog, props);
  (findAll("[data-test=strict-keep-row] input")[2] as HTMLInputElement).click();
  assert.deepEqual(emitted["update:picked"], [[["github", "linear", "sentry"]]]);
  (find("[data-test=strict-go]") as HTMLButtonElement).click();
  assert.equal(emitted.confirm?.length, 1);
  (find("[data-test=strict-cancel]") as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:open"], [[false]]);
  assert.equal(emitted.confirm?.length, 1);
});

test("352:C10 with no box ticked the button says no connector and the line to be written is mcp = []", async () => {
  const { find } = await mount(StrictDialog, { ...props, asked: [], picked: [] });
  assert.match(find("[data-test=strict-go]")!.textContent!, /Passer à aucun connecteur/);
  assert.match(find("[data-test=strict-empty]")!.textContent!, /mcp = \[\]/);
  const ticked = await mount(StrictDialog, props);
  assert.equal(ticked.find("[data-test=strict-empty]"), null);
});
