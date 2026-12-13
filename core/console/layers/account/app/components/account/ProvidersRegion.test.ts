// The page's body (card 463, T3b): the providers the instance added, one section each, and what lets the Director add or remove one.
// On the fake gateway: it opens empty, « Ajouter un provider » opens the choice in place, a provider added leaves the choice, « Retirer » asks first.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./ProvidersRegion.vue";

startEach(import.meta.url);

const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };
const NONE = { email: "", seen: "", seen_at: null, differs: false };
const OUT = { logged_in: false, method: "", provider: "", email: "", organization: "", plan: "", expires_at: "", login: null, expected: NONE, setup: false };
const NOT_READ = { reading: null, level: "neutral", fresh: false, probed_at: "2026-12-07T10:00:00Z", problem: "" };
const row = (harness: string, name: string, added: boolean) => ({ harness, name, added });

/** The ledger as a fake: what is added now, which PUT and DELETE change. */
function ledger(added: string[]) {
  const list = () => [row("claude", "Claude Code", added.includes("claude")), row("vibe", "Mistral Vibe", added.includes("vibe"))];
  gateway.on("GET /api/account/providers", () => list());
  gateway.on("PUT /api/account/providers/claude", () => { added.push("claude"); return row("claude", "Claude Code", true); });
  gateway.on("PUT /api/account/providers/vibe", () => { added.push("vibe"); return row("vibe", "Mistral Vibe", true); });
  gateway.on("DELETE /api/account/providers/claude", () => { added.splice(added.indexOf("claude"), 1); return null; });
  gateway.on("GET /api/account", OUT);
  gateway.on("GET /api/account/quota", NOT_READ);
}
const shown = async (added: string[]) => { ledger(added); const m = await mount(Region, {}); await settle(); return m; };
const sections = (findAll: (s: string) => Element[]) => findAll("[data-test=provider-region]").map((s) => s.getAttribute("data-provider"));

test("463:C11 with no provider added the page says so, with one button and no section", async () => {
  const { find, findAll } = await shown([]);
  assert.deepEqual(sections(findAll), []);
  assert.match(find("[data-test=providers-empty]")!.textContent!, /Aucun provider : aucune session ne peut tourner\.\s*Ajoutez celui de vos agents\./);
  assert.equal(findAll("button").length, 1);
  assert.match(find("[data-test=provider-add]")!.textContent!, /Ajouter un provider/);
  assert.equal(find("[data-test=provider-pick-claude]"), null);
});

test("463:C12 « Ajouter » opens the choice in the page; Claude Code puts PUT, shows its section and leaves the choice", async () => {
  const { find, findAll } = await shown([]);
  await click(find("[data-test=provider-add]"));
  assert.ok(find("[data-test=provider-pick-claude]"));
  assert.ok(find("[data-test=provider-pick-vibe]"));
  assert.equal(findAll("[data-test=provider-pick-claude] svg").length, 1);   // each with its logo
  await click(find("[data-test=provider-pick-claude]"));
  assert.equal(gateway.to("PUT /api/account/providers/claude").length, 1);
  assert.deepEqual(sections(findAll), ["claude"]);
  assert.equal(find("[data-test=providers-empty]"), null);
  await click(find("[data-test=provider-add]"));
  assert.equal(find("[data-test=provider-pick-claude]"), null);
  assert.ok(find("[data-test=provider-pick-vibe]"));
});

test("463:C12 with both providers added there is no button to add", async () => {
  const { find, findAll } = await shown(["claude", "vibe"]);
  assert.deepEqual(sections(findAll), ["claude", "vibe"]);
  assert.equal(find("[data-test=provider-add]"), null);
});

test("463:C12 « Retirer » asks in the section before DELETE, and « Annuler » changes nothing", async () => {
  const { find, findAll } = await shown(["claude"]);
  await click(find("[data-test=provider-remove]"));
  assert.equal(gateway.to("DELETE /api/account/providers/claude").length, 0);
  assert.match(find("[data-test=provider-remove-ask]")!.textContent!, /Retirer Claude Code de cette instance \? Debussy s'en déconnecte ; les agents qui tournent sur Claude Code ne peuvent plus tourner\./);
  await click(find("[data-test=provider-remove-no]"));
  assert.equal(find("[data-test=provider-remove-ask]"), null);
  await click(find("[data-test=provider-remove]"));
  await click(find("[data-test=provider-remove-yes]"));
  assert.equal(gateway.to("DELETE /api/account/providers/claude").length, 1);
  assert.deepEqual(sections(findAll), []);
  assert.ok(find("[data-test=providers-empty]"));
});

test("463:C12 a 409 on « Retirer » stays in the section, under the button", async () => {
  const { find, findAll } = await shown(["claude"]);
  gateway.on("DELETE /api/account/providers/claude", () => { throw gateway.failure(409, "Une session de Claude Code tourne", "RUNNING"); });
  await click(find("[data-test=provider-remove]"));
  await click(find("[data-test=provider-remove-yes]"));
  assert.deepEqual(sections(findAll), ["claude"]);
  assert.match(find("[data-test=provider-foot] [role=alert]")!.textContent!, /session|tourne/i);
});

test("463:C13 the choice says what this machine has beside each provider it offers", async () => {
  const { find } = await shown([]);
  gateway.on("GET /api/account/found", (c: { query?: { harness?: string } }) =>
    c.query?.harness === "vibe" ? { ...OUT, harness: "vibe", logged_in: true, hint: "abcd", source: "~/.vibe/.env", plan: "" } : OUT);
  await click(find("[data-test=provider-add]"));
  assert.match(find("[data-test=provider-found-vibe]")!.textContent!, /Forfait trouvé : clé …abcd/);
  assert.match(find("[data-test=provider-found-claude]")!.textContent!, /Rien sur cette machine/);
});
