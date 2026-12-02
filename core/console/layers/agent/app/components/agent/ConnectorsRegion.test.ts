// An agent's Connectors tab on the fake gateway: it reads the agent and the catalogue; attaching on a strict key sends connect, on an agent with no key opens
// the strict dialog and sends nothing until it is confirmed; the toast's Annuler undoes; a refusal is a notice and the table does not change.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./ConnectorsRegion.vue";

startEach(import.meta.url);

const line = (server: string, state = "connected", more: Record<string, unknown> = {}) => ({ server, state, status: "", ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", pending: "", ...more });
const entry = (server: string) => ({ server, state: "connected", defined: true, uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "" });
const KEY = { declared: ["github"], harness: "claude", unread: false, lines: [line("github")], leaks: [], seen: 0, idle: 0, suggested: [], to_define: [], problems: 0, unreadable: "", strict: null, detached: [], attachable: ["linear"], mode: "strict" };
const NO_KEY = {
  ...KEY, declared: null, mode: "account", attachable: ["github", "linear"], seen: 3, idle: 1, suggested: ["github", "notion"], lines: [line("github", "connected", { ok: 5 }), line("notion", "connected", { ok: 2 })],
  strict: { account: 3, never_called: 1, lost: 2, used: 1, keeps: [{ server: "github", ok: 5, ko: 0, called: true, kept: true, absent: [] }, { server: "linear", ok: 0, ko: 0, called: false, kept: false, absent: [] }], loses: [{ server: "notion", ok: 2, ko: 0, to_define: true }] },
};
const props = { agent: "r", now: Date.parse("2026-11-26T10:14:00Z") };
const serve = (connectors: unknown) => {
  gateway.on("GET /api/agents/r", () => ({ agent: { id: "r", name: "Ravel" }, versions: [{ number: 14, declared: true }], connectors }));
  gateway.on("GET /api/connectors", () => ({ entries: [entry("github"), entry("linear")], seen: [], to_fix: 0, unreadable: "", tally: [], using: 0, absent: 0 }));
  gateway.on("PATCH /api/agents/r", () => ({ agent: "r" }));
  gateway.on("GET /api/agents/r/strict", () => NO_KEY.strict);
};
const patches = () => gateway.to("PATCH /api/agents/r").map((c) => c.body);
const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };

test("it reads the agent and the catalogue; attaching on a strict key sends connect alone, and the servers offered exclude those attached", async () => {
  serve(KEY);
  const { find, findAll } = await mount(Region, props);
  await settle();
  assert.deepEqual(findAll("[data-test=attach-server]").map((r) => r.textContent!.trim()), ["linear"]);
  await click(find("[data-test=attach-pop] input"));
  await click(find("[data-test=attach-go]"));
  assert.deepEqual(patches(), [{ connect: ["linear"] }]);
  assert.match(nuxt.toasts[0]!.title, /linear attaché à Ravel · prochaine mission/);
  assert.equal(find("[data-test=strict-dialog]"), null);
});

test("with no key, attaching opens the dialog and sends no PATCH; Annuler sends none either; confirming sends connect and strict", async () => {
  serve(NO_KEY);
  const { find, findAll } = await mount(Region, props);
  await settle();
  await click(findAll("[data-test=attach-pop] input")[1]!);
  await click(find("[data-test=attach-go]"));
  assert.ok(find("[data-test=strict-dialog]"));
  assert.deepEqual(patches(), []);
  await click(find("[data-test=strict-cancel]"));
  assert.equal(find("[data-test=strict-dialog]"), null);
  assert.deepEqual(patches(), []);
  await click(findAll("[data-test=attach-pop] input")[1]!);
  await click(find("[data-test=attach-go]"));
  assert.equal(findAll("[data-test=strict-keep-row] input").filter((i) => (i as HTMLInputElement).checked).length, 2);   // linear asked, github called
  await click(find("[data-test=strict-go]"));
  assert.deepEqual(patches(), [{ connect: ["linear", "github"], strict: true }]);
});

test("the toast's Annuler of a passage to strict sends account; a detach sends disconnect and has no Annuler", async () => {
  serve(NO_KEY);
  const { find } = await mount(Region, props);
  await settle();
  await click(find("[data-test=attach-pop] input"));
  await click(find("[data-test=attach-go]"));
  await click(find("[data-test=strict-go]"));
  assert.deepEqual(patches(), [{ connect: ["github"], strict: true }]);
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches()[1], { account: true });
  gateway.routes.clear();
  serve(KEY);
  gateway.calls.length = 0;
  const again = await mount(Region, props);
  await settle();
  await click(again.find("[data-test=agent-mcp-detach]"));
  assert.deepEqual(patches(), [{ disconnect: ["github"] }]);
  assert.equal(nuxt.toasts[1]!.actions, undefined);   // a detach says so, and has no Annuler: the strict passage alone has one
});

test("a refusal (422) is a notice, and the table does not change", async () => {
  serve(KEY);
  gateway.on("PATCH /api/agents/r", () => { throw gateway.failure(422, "serveur non défini"); });
  const { find, findAll } = await mount(Region, props);
  await settle();
  await click(find("[data-test=agent-mcp-detach]"));
  assert.match(find("[data-test=agent-mcp-failure]")!.textContent!, /serveur non défini/);
  assert.deepEqual(findAll("[data-test=agent-mcp-lines] [data-test=agent-mcp]").map((r) => r.querySelector(".mcp-name")!.textContent), ["github"]);
  assert.equal(nuxt.toasts.length, 0);
});

test("the version a mission born now is of is read from the agent's page, and said once something waits for the next mission", async () => {
  serve({ ...KEY, lines: [line("github", "connected", { pending: "next" })] });
  const { find } = await mount(Region, props);
  await settle();
  assert.match(find("[data-test=agent-mcp-version]")!.textContent!, /v14 · effective à la prochaine mission/);
});
