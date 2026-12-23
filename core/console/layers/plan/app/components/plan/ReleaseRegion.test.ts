import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import ReleaseRegion from "./ReleaseRegion.vue";

startEach(import.meta.url);

const CUT = { columns: "release", rows: "none", scope: "all" };
const release = (n: number, name: string, state: string) =>
  ({ key: `release:${n}`, name, date: "", horizon: "", state, features: [], delivered_at: "", delivered_by: "", delivered_by_name: "", progress: { total: 2, done: state === "ready" ? 2 : 0, failed: 0, working: 0, to_arm: 0 } });

function serve(releases: ReturnType<typeof release>[], director = true) {
  gateway.on("GET /api/plan", () => ({ cut: CUT, columns: [], releases, triage: [], problem: "" }));
  gateway.on("GET /api/director", () => ({ director, login: "", asks: "key", instance: "", language: "fr" }));
  gateway.on("POST /api/plan/releases", (call: { body?: unknown }) => {
    const { name } = call.body as { name: string };
    releases.push(release(releases.length + 1, name, "open"));
    return releases.at(-1);
  });
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => {
    const { key } = call.body as { key: string };
    releases.splice(releases.findIndex((r) => r.key === key), 1);
    return { key, before: { kind: "delivered" }, after: { kind: "delivered" } };
  });
}
const type = (el: Element, text: string) => { (el as HTMLInputElement).value = text; el.dispatchEvent(new Event("input", { bubbles: true })); };
const region = async () => { const m = await mount(ReleaseRegion); await settle(); return m; };

test("it draws each release to deliver with its state, read by release", async () => {
  serve([release(1, "1.0", "ready"), release(2, "2.0", "open")]);
  const { findAll } = await region();
  assert.deepEqual(findAll("[data-test=plan-release-state]").map((s) => s.textContent?.trim()), ["Prête", "Ouverte"]);
  assert.deepEqual(gateway.to("GET /api/plan")[0]!.query, CUT);
  assert.equal(gateway.calls.some((c) => c.path.startsWith("/api/cards")), false);
});

test("a release is made from a name and an indicative date, and appears", async () => {
  serve([]);
  const { find, findAll } = await region();
  type(find("[data-test=plan-release-name]")!, "1.0");
  type(find("[data-test=plan-release-date]")!, "2027-03-01");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/releases")[0]!.body, { name: "1.0", date: "2027-03-01" });
  assert.equal(findAll("[data-test=plan-release]").length, 1);
});

test("the Director delivers a ready release, which leaves the read", async () => {
  serve([release(1, "1.0", "ready")]);
  const { find, findAll } = await region();
  (find("[data-test=plan-release-deliver]") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[0]!.body, { key: "release:1", change: { kind: "delivered" } });
  assert.equal(findAll("[data-test=plan-release]").length, 0);
});

test("whoever is not the Director is offered no delivery", async () => {
  serve([release(1, "1.0", "ready")], false);
  assert.equal((await region()).find("[data-test=plan-release-deliver]"), null);
});

test("a refusal of the plan is told and the release stays", async () => {
  serve([release(1, "1.0", "ready")]);
  gateway.on("POST /api/plan/changes", () => { throw gateway.failure(409, "livrer une release est l'acte du Directeur"); });
  const { find, findAll } = await region();
  (find("[data-test=plan-release-deliver]") as HTMLElement).click();
  await settle();
  assert.match(find("[data-test=plan-failure]")!.textContent ?? "", /acte du Directeur/);
  assert.equal(findAll("[data-test=plan-release]").length, 1);
});

test("the note on delivering speaks to the Director, « vous », never of them", async () => {
  serve([release(1, "1.0", "open")]);
  const { body } = await region().then((m) => ({ body: m.find("[data-test=plan-releases]")!.textContent ?? "" }));
  assert.match(body, /vous seul la livrez/);
  assert.doesNotMatch(body, /Directeur/);
});
