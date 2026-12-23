import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { RunnerView } from "../../utils/sessions.ts";
import Runners from "./Runners.vue";

const HUB: RunnerView = { id: "", director: "", name: "", joined_at: "2026-11-01T08:00:00Z", seen_at: "", retired_at: "", protocol: 1, absent: "" };
const LAPTOP: RunnerView = { id: "r-7f3a", director: "alice", name: "laptop", joined_at: "2026-11-02T08:00:00Z", seen_at: "2026-11-02T09:30:00Z", retired_at: "", protocol: 1, absent: "" };
const draw = (runners: RunnerView[]) => mount(Runners, { runners });

test("the Hub's runner is the siège, for the shared work, and has no id to copy", async () => {
  const { find, findAll } = await draw([HUB]);
  const row = find("[data-test=runner]")!;
  assert.match(row.textContent ?? "", /siège/);
  assert.equal(row.querySelector("b")!.getAttribute("title"), "la machine qui héberge l'instance");
  assert.match(row.textContent ?? "", /travail partagé/);
  assert.equal(findAll("[data-test=copy-id]").length, 0);
});

test("a runner is read by its name and its Director, with its protocol and when it was last heard, its id only to copy", async () => {
  const { find } = await draw([HUB, LAPTOP]);
  const row = find("[data-test=runner][data-runner=r-7f3a]")!;
  assert.match(row.textContent ?? "", /laptop/);
  assert.match(row.textContent ?? "", /alice/);
  assert.match(row.textContent ?? "", /protocole 1/);
  assert.match(row.textContent ?? "", /entendu/);
  assert.doesNotMatch(row.textContent ?? "", /r-7f3a/);
  assert.ok(row.querySelector("[data-test=copy-id]"));
});

test("a silent runner says since when it was last heard, a retired one since when it is gone", async () => {
  const silent = { ...LAPTOP, absent: "silencieux depuis 2026-11-02T09:30:00Z" };
  const retired = { ...LAPTOP, id: "r-2", name: "old", absent: "retiré depuis 2026-11-03T10:00:00Z", retired_at: "2026-11-03T10:00:00Z" };
  const { find } = await draw([silent, retired]);
  assert.match(find("[data-runner=r-7f3a]")!.textContent ?? "", /silencieux depuis/);
  assert.equal(find("[data-runner=r-7f3a] [data-test=runner-state]")!.getAttribute("data-state"), "silent");
  assert.match(find("[data-runner=r-2]")!.textContent ?? "", /retiré depuis/);
  assert.equal(find("[data-runner=r-2] [data-test=runner-state]")!.getAttribute("data-state"), "retired");
});

test("a runner joined and never heard says so", async () => {
  const { find } = await draw([{ ...LAPTOP, seen_at: "" }]);
  assert.match(find("[data-test=runner]")!.textContent ?? "", /jamais entendu/);
});
