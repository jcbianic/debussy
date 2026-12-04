// The plan's team in the rail, on the fake gateway: the recruits the plan declares, who waits for the Director, a click that opens a conversation, the empty state that names the file.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import TeamRegion from "./TeamRegion.vue";

startEach(import.meta.url);

const recruit = (agent: string, name: string, extra: object = {}) => ({ agent, agent_name: name, has_face: false, working: false, awaits: false, ...extra });
const region = async (props: { recruit?: string } = {}) => { const m = await mount(TeamRegion, { recruit: "", ...props }); await settle(); return m; };

test("346:C1 the recruits the plan declares are listed by name, from the plan's route", async () => {
  gateway.on("GET /api/plan/recruits", [recruit("satie", "Satie"), recruit("ravel", "Ravel")]);
  const { findAll } = await region();
  assert.deepEqual(findAll("[data-test=plan-recruit]").map((r) => r.textContent?.includes("Satie") ? "Satie" : r.textContent?.includes("Ravel") ? "Ravel" : "?"), ["Satie", "Ravel"]);
});

test("346:C1 a recruit whose conversation has the last word says it waits for the Director's answer", async () => {
  gateway.on("GET /api/plan/recruits", [recruit("satie", "Satie", { awaits: true }), recruit("ravel", "Ravel")]);
  const { findAll } = await region();
  const [satie, ravel] = findAll("[data-test=plan-recruit]");
  assert.equal(satie!.parentElement!.hasAttribute("data-awaits"), true);
  assert.match(satie!.textContent ?? "", /Attend votre réponse/);
  assert.equal(ravel!.parentElement!.hasAttribute("data-awaits"), false);
});

test("346:C2 a click on a recruit asks for its conversation, by its id", async () => {
  gateway.on("GET /api/plan/recruits", [recruit("satie", "Satie")]);
  const { find, emitted } = await region();
  (find("[data-test=plan-recruit]") as HTMLElement).click();
  await settle();
  assert.deepEqual(emitted["update:recruit"], [["satie"]]);
});

test("346:C2 with a conversation open, the team shrinks to faces, the one spoken to marked, and a click on another switches", async () => {
  gateway.on("GET /api/plan/recruits", [recruit("satie", "Satie"), recruit("ravel", "Ravel")]);
  const { find, findAll, emitted } = await region({ recruit: "satie" });
  assert.equal(find("[data-test=plan-recruit]"), null);
  const faces = findAll("[data-test=plan-recruit-face]");
  assert.equal(faces.length, 2);
  assert.equal(faces[0]!.getAttribute("aria-current"), "true");
  (faces[1] as HTMLElement).click();
  assert.deepEqual(emitted["update:recruit"], [["ravel"]]);
});

test("346:C1 a plan with no team names the file that declares it, and the line to write", async () => {
  gateway.on("GET /api/plan/recruits", []);
  const { find } = await region();
  assert.match(find("[data-test=plan-team-empty]")!.textContent ?? "", /plans\/plan\.toml/);
  assert.match(find("[data-test=plan-team-empty] pre")!.textContent ?? "", /recruits = \[/);
});
