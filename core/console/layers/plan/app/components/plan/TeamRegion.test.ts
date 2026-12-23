import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import TeamRegion from "./TeamRegion.vue";

startEach(import.meta.url);

const recruit = (agent: string, name: string, extra: object = {}) => ({ agent, agent_name: name, has_face: false, title: "", description: "", working: false, awaits: false, ...extra });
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

test("346:C1 a plan with no team is a closed section counting 0; unfolded it is one line, which gives the file and the line to write when asked", async () => {
  gateway.on("GET /api/plan/recruits", []);
  const { find } = await region();
  const fold = find("section.fold")!;
  const click = async (selector: string) => { (find(selector) as HTMLElement).click(); await settle(); };
  assert.equal(fold.hasAttribute("data-open"), false);
  assert.equal(find(".fold__head .num")!.textContent, "0");
  assert.equal(find("pre"), null);
  await click(".fold__head");
  assert.equal(fold.hasAttribute("data-open"), true);
  assert.equal(find("[data-test=plan-team-empty]")!.textContent?.trim(), "Pas d'équipe du plan · comment en déclarer une");
  await click("[data-test=plan-team-empty] button");
  assert.match(find("[data-test=plan-team-empty] pre")!.textContent ?? "", /plans\/plan\.toml\s+recruits = \[/);
});

test("a plan with a team opens its section, which says how many they are", async () => {
  gateway.on("GET /api/plan/recruits", [recruit("satie", "Satie"), recruit("ravel", "Ravel")]);
  const { find } = await region();
  assert.equal(find("section.fold")!.hasAttribute("data-open"), true);
  assert.equal(find(".fold__head .num")!.textContent, "2");
});

test("393:C1 a recruit with a title shows it after its name, one without shows none", async () => {
  gateway.on("GET /api/plan/recruits", [recruit("ravel", "Ravel", { title: "Product Owner" }), recruit("satie", "Satie")]);
  const { findAll } = await region();
  const [ravel, satie] = findAll("[data-test=plan-recruit]");
  assert.equal(ravel!.querySelector("[data-test=role]")?.textContent?.trim(), "Product Owner");
  assert.equal(satie!.querySelector("[data-test=role]"), null);
});

test("393:C1 with a conversation open, the face says « Parler à Ravel, Product Owner » in its tooltip and its accessible name", async () => {
  gateway.on("GET /api/plan/recruits", [recruit("ravel", "Ravel", { title: "Product Owner" })]);
  const { find } = await region({ recruit: "ravel" });
  const face = find("[data-test=plan-recruit-face]")!;
  assert.equal(face.getAttribute("title"), "Parler à Ravel, Product Owner");
  assert.equal(face.getAttribute("aria-label"), "Parler à Ravel, Product Owner");
});
