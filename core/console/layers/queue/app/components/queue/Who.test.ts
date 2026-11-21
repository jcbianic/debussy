import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Who from "./Who.vue";

const job = (over = {}) => ({ owner: "ab12", owner_name: "Ravel", owner_where: [] as { key: string; name: string }[], ...over });

test("a job says who it is for, and the agent, its card and its board each lead to their page", async () => {
  const { find, findAll } = await mount(Who, { job: job({ owner_where: [{ key: "agent:ravel", name: "Ravel" }, { key: "card:3", name: "carte #3" }, { key: "board:alpha", name: "Alpha" }] }) });
  assert.deepEqual(findAll("a").map((a) => [a.textContent, a.getAttribute("href")]), [["Ravel", "/organisation/ravel"], ["carte #3", "/cards/3"], ["Alpha", "/boards/alpha"]]);
  assert.equal(find("[data-test=queue-owner]")!.textContent!.replace(/\s+/g, " ").trim(), "Ravel carte #3 · Alpha");
});

test("with no place the name is shown alone, as text", async () => {
  const { find, findAll } = await mount(Who, { job: job({ owner_name: "Directeur" }) });
  assert.equal(find("[data-test=queue-owner]")!.textContent!.trim(), "Directeur");
  assert.equal(findAll("a").length, 0);
});

test("a place whose kind has no page stays text", async () => {
  const { findAll, find } = await mount(Who, { job: job({ owner_name: "x", owner_where: [{ key: "ticket:7", name: "ticket 7" }] }) });
  assert.equal(findAll("a").length, 0);
  assert.match(find("[data-test=queue-owner]")!.textContent!, /ticket 7/);
});
