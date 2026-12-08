// The setup region on the fake gateway, on the Home and on the Instance page: the way into the conversation with the steward (card 421, § 3).
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./SetupRegion.vue";

startEach(import.meta.url);

const IDS = ["product", "library", "steward", "proposal", "board", "agents", "card"];
const setup = (done: number, more: Record<string, unknown> = {}) => ({
  steps: IDS.map((id, i) => ({ id, done: i < done, detail: i >= done ? "" : id === "product" ? "acme/app" : id === "steward" ? "Satie" : id === "library" ? "jcbianic/debussy-templates" : "", session: id === "proposal" && i < done ? "s 4" : "" })),
  next: IDS[done] ?? "", open: done < 7, count: done, ...more,
});
const shown = async (mode: "home" | "instance", s: object) => {
  gateway.on("GET /api/instance/setup", s);
  const m = await mount(Region, { mode });
  await settle();
  return m;
};
const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };

for (const mode of ["home", "instance"] as const) {
  test(`421:C4 on the ${mode === "home" ? "Home" : "Instance page"}, the next step is the proposal: an invitation by the steward's name and the button, nothing launched`, async () => {
    const { find, findAll } = await shown(mode, setup(3));
    assert.equal(findAll("[data-test^=setup-step-]").length, 7);
    assert.equal(find("[data-test=setup-step-proposal]")!.getAttribute("data-state"), "next");
    assert.match(find("[data-test=setup-invite]")!.textContent!, /Satie lit ton dépôt et te propose un board et une équipe\. Il ne modifie rien et ne tire rien sans toi\./);
    assert.equal(find("[data-test=setup-propose]")!.textContent!.trim(), "Laisser l'intendant proposer");
    assert.equal(find("[data-test=setup-propose]")!.getAttribute("aria-expanded"), "false");
    assert.equal(find("[data-test=setup-ask]"), null);
    assert.equal(gateway.to("POST /api/instance/setup/sessions").length, 0);
  });
}

test("421:C4 the click opens the composer on the spot, with the focus and a request that names the Product; it launches nothing", async () => {
  const { find } = await shown("home", setup(3));
  await click(find("[data-test=setup-propose]"));
  assert.equal(find("[data-test=setup-propose]")!.getAttribute("aria-expanded"), "true");
  const field = find("[data-test=setup-ask] textarea") as HTMLTextAreaElement;
  assert.equal(field.value, "Analyse le dépôt acme/app et propose-moi un board et une équipe adaptés.");
  assert.equal(document.activeElement, field, "the composer has the focus");
  assert.equal(field.selectionStart, field.value.length, "the caret is at the end");
  assert.equal(gateway.to("POST /api/instance/setup/sessions").length, 0);
  assert.deepEqual(nuxt.navigations, []);
});

test("421:C4 the suggestions add to the request; the send button is « Lancer l'analyse », a line says where the conversation goes on", async () => {
  const { find, findAll } = await shown("instance", setup(3));
  await click(find("[data-test=setup-propose]"));
  assert.deepEqual(findAll("[data-test=setup-suggestion]").map((b) => b.textContent!.trim()), ["Je travaille seul.", "Mes PR passent par une revue humaine.", "Je veux un flux léger."]);
  await click(findAll("[data-test=setup-suggestion]")[0]!);
  assert.equal((find("[data-test=setup-ask] textarea") as HTMLTextAreaElement).value, "Analyse le dépôt acme/app et propose-moi un board et une équipe adaptés. Je travaille seul.");
  assert.equal(find("[data-test=setup-ask] .composer__send")!.getAttribute("aria-label"), "Lancer l'analyse");
  assert.equal(find("[data-test=setup-ask-hint]")!.textContent, "Tu poursuis la conversation sur la page du sujet.");
});

test("421:C4 Escape closes the composer and sends nothing; the button opens it again", async () => {
  const { find } = await shown("home", setup(3));
  await click(find("[data-test=setup-propose]"));
  find("[data-test=setup-ask] textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await settle();
  assert.equal(find("[data-test=setup-ask]"), null);
  assert.equal(find("[data-test=setup-propose]")!.getAttribute("aria-expanded"), "false");
  assert.equal(gateway.to("POST /api/instance/setup/sessions").length, 0);
});

test("421:C5 sending asks the proposal and opens the conversation's page; the step is then ticked and the entry becomes « Reprendre »", async () => {
  let asked = false;
  gateway.on("GET /api/instance/setup", () => setup(asked ? 4 : 3));
  gateway.on("POST /api/instance/setup/sessions", () => { asked = true; return { session: "s 4" }; });
  const { find } = await mount(Region, { mode: "home" });
  await settle();
  await click(find("[data-test=setup-propose]"));
  await click(find("[data-test=setup-ask] .composer__send"));
  assert.deepEqual(gateway.to("POST /api/instance/setup/sessions")[0]!.body, { text: "Analyse le dépôt acme/app et propose-moi un board et une équipe adaptés." });
  assert.deepEqual(nuxt.navigations, ["/observability/sessions/s%204"]);
  assert.equal(find("[data-test=setup-step-proposal]")!.getAttribute("data-state"), "done");
  assert.equal(find("[data-test=setup-propose]"), null);
});

test("421:C5 once the proposal is asked the button is gone and the region offers to resume the conversation with the steward", async () => {
  const { find } = await shown("instance", setup(4));
  assert.equal(find("[data-test=setup-propose]"), null);
  const link = find("[data-test=setup-resume]")!;
  assert.equal(link.textContent!.trim(), "Reprendre la conversation avec Satie");
  assert.equal(link.getAttribute("href"), "/observability/sessions/s%204");
  assert.equal(find("[data-test=setup-act]")!.getAttribute("data-act"), "board");
  assert.equal(find("[data-test=setup-board]")!.getAttribute("href"), "/library/boards");
});

test("421:C5 without the library or the steward there is no button: the missing step and the command to copy", async () => {
  const { find } = await shown("home", setup(1));
  assert.equal(find("[data-test=setup-propose]"), null);
  assert.equal(find("[data-test=setup-step-library]")!.getAttribute("data-state"), "next");
  assert.equal(find("[data-test=setup-equip]")!.textContent!.trim(), "debussy instance setup --equip");
  const withLibrary = await shown("home", setup(2));
  assert.equal(withLibrary.find("[data-test=setup-propose]"), null, "the steward is not drawn yet");
});

test("the instance page lists the proof of each done step", async () => {
  const { find } = await shown("instance", setup(3));
  assert.equal(find("[data-test=setup-proof-product]")!.textContent, "acme/app");
  assert.equal(find("[data-test=setup-proof-steward]")!.textContent, "Satie");
  assert.equal(find("[data-test=setup-count]")!.textContent, "3/7");
});

test("a region that is not open draws nothing, and bare Debussy has none", async () => {
  assert.equal((await shown("home", setup(7))).find("[data-test=setup]"), null);
  assert.equal((await shown("instance", setup(4, { open: false }))).find("[data-test=setup]"), null);
  gateway.on("GET /api/instance/setup", () => { throw gateway.failure(404, "Debussy tourne nu"); });
  const bare = await mount(Region, { mode: "home" });
  await settle();
  assert.equal(bare.find("[data-test=setup]"), null);
});

test("without a persona the steward is « l'intendant »", async () => {
  const s = setup(3);
  s.steps[2]!.detail = "";
  const { find } = await shown("home", s);
  assert.match(find("[data-test=setup-invite]")!.textContent!, /^l'intendant lit ton dépôt/);
});

test("421:C4 a setup that cannot be read says so, with a way to read it again, and a bare Debussy draws nothing", async () => {
  gateway.on("GET /api/instance/setup", () => { throw gateway.failure(500, "boom"); });
  const failed = await mount(Region, { mode: "home" });
  await settle();
  assert.ok(failed.find("[data-test=setup-error]"), "the Home is not left empty");
  gateway.on("GET /api/instance/setup", setup(3));
  await click(failed.find("[data-test=setup-retry]"));
  assert.equal(failed.find("[data-test=setup-error]"), null);
  assert.ok(failed.find("[data-test=setup]"));
  gateway.on("GET /api/instance/setup", () => { throw gateway.failure(404, "Debussy tourne nu"); });
  const bare = await mount(Region, { mode: "home" });
  await settle();
  assert.equal(bare.find("[data-test=setup-error]"), null);
});
