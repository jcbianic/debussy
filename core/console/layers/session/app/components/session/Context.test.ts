import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Access from "./Access.vue";
import Context from "./Context.vue";

test("the ring draws the brick's share and level, never its own", async () => {
  const { find } = await mount(Context, { context: { used: 300_000, window: 200_000, model: "", share: 1, level: "bad" } });
  assert.equal(find(".gauge")!.getAttribute("data-tone"), "bad");
  assert.equal(find(".gauge__center b")!.textContent, "100 %");
  assert.match(find("[data-test=context]")!.textContent ?? "", /Reste\s*0/);
});

test("an unknown window shows no share, no tint and no rest", async () => {
  const { find } = await mount(Context, { context: { used: 150_000, window: 0, model: "claude-foo-9", share: null, level: "unknown" } });
  assert.equal(find(".gauge")!.getAttribute("data-tone"), "neutral");
  assert.equal(find(".gauge__center b")!.textContent, "—");
  const text = find("[data-test=context]")!.textContent ?? "";
  assert.match(text, /fenêtre inconnue/);
  assert.doesNotMatch(text, /%|Reste/);
});

test("the tokens are whole numbers with their unit, in both languages", async () => {
  const said = async () => (await mount(Context, { context: { used: 26_400, window: 200_000, model: "", share: 0.13, level: "ok" } })).find("[data-test=context]")!.textContent!;
  assert.match(await said(), /26\u202F400 \/ 200\u202F000 tokens/);
  assert.match(await inLanguage("en", said), /26,400 \/ 200,000 tokens/);
});

test("the permissions are said in words, the harness's own in the tooltip; a mode with no words reads as it is", async () => {
  const mode = async (m: string) => { const b = (await mount(Access, { access: { mode: m, tools: [] } })).find("b")!; return [b.textContent, b.getAttribute("title")]; };
  assert.deepEqual(await mode("bypassPermissions"), ["toutes permissions", "bypassPermissions"]);
  assert.deepEqual(await inLanguage("en", () => mode("bypassPermissions")), ["all permissions", "bypassPermissions"]);
  assert.deepEqual(await mode("plan"), ["plan", "plan"]);
});
