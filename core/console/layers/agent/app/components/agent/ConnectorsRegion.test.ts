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
  gateway.on("GET /api/agents/r", () => ({ agent: { id: "r", name: "Ravel", shown: "Ravel" }, versions: [{ number: 14, declared: true }], connectors }));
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

const late = () => new Promise(() => undefined), refused = () => { throw gateway.failure(422, "library.toml ne se lit pas"); };
for (const [when, attachable, answer, offered, why] of [
  ["while the catalogue is not read, what may be attached is not said to be nothing", ["linear"], late, "…", ""],
  ["the agent's own page says that nothing may be attached, whatever the catalogue", [], late, "Aucun autre serveur défini dans mcp.toml.", ""],
  ["a catalogue refused says why", ["linear"], refused, "…", "library.toml ne se lit pas"],
] as const) {
  test(when, async () => {
    serve({ ...KEY, attachable });
    gateway.on("GET /api/connectors", answer);
    const { find } = await mount(Region, props);
    await settle();
    assert.deepEqual([find("[data-test=attach-none]")!.textContent!.trim(), find("[data-test=agent-mcp-failure]")?.textContent!.trim() ?? ""], [offered, why]);
  });
}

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
  assert.equal(findAll("[data-test=strict-keep-row] input").filter((i) => (i as HTMLInputElement).checked).length, 2);
  await click(find("[data-test=strict-go]"));
  assert.deepEqual(patches(), [{ connect: ["linear", "github"], strict: true }]);
});

test("the toast's Annuler of a passage to strict sends account; a detach sends disconnect and has no Annuler", async () => {
  serve(NO_KEY);
  const { find, unmount } = await mount(Region, props);
  await settle();
  await click(find("[data-test=attach-pop] input"));
  await click(find("[data-test=attach-go]"));
  await click(find("[data-test=strict-go]"));
  assert.deepEqual(patches(), [{ connect: ["github"], strict: true }]);
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches()[1], { account: true });
  unmount();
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

const NONE = { ...KEY, declared: [], lines: [], mode: "none", attachable: ["github", "linear"] };
const seg = (find: (s: string) => Element | null, i: number) => click(find(`[data-test=agent-mcp-mode] button:nth-child(${i})`));

test("a click on a segment sends nothing, whatever the mode it asks", async () => {
  serve(KEY);
  const { find } = await mount(Region, props);
  await settle();
  await seg(find, 1);
  await seg(find, 3);
  assert.deepEqual(patches(), []);
  assert.ok(find("[data-test=mode-banner]"));
});

test("352:C10 strict → account: a banner, Annuler writes nothing, the act sends account, and the toast's Annuler puts the key back", async () => {
  serve(KEY);
  const { find } = await mount(Region, props);
  await settle();
  await seg(find, 1);
  await click(find("[data-test=mode-cancel]"));
  assert.equal(find("[data-test=mode-banner]"), null);
  assert.deepEqual(patches(), []);
  await seg(find, 1);
  await click(find("[data-test=mode-go]"));
  assert.deepEqual(patches(), [{ account: true }]);
  assert.equal(find("[data-test=mode-banner]"), null);
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches()[1], { strict: true, connect: ["github"] });
});

test("352:C10 after the write the rail's read says account: the segment pressed is Compte", async () => {
  serve(KEY);
  gateway.on("PATCH /api/agents/r", () => { serve(NO_KEY); return { agent: "r" }; });
  const { find } = await mount(Region, props);
  await settle();
  await seg(find, 1);
  await click(find("[data-test=mode-go]"));
  assert.equal(find("[data-test=agent-mcp-mode] button[aria-pressed=true]")!.textContent!.trim(), "Compte");
});

test("strict → none: a banner, then disconnect of every server, with an Annuler that connects them back", async () => {
  serve({ ...KEY, declared: ["github", "linear"], lines: [line("github"), line("linear")] });
  const { find } = await mount(Region, props);
  await settle();
  await seg(find, 3);
  assert.deepEqual(patches(), []);
  await click(find("[data-test=mode-go]"));
  assert.deepEqual(patches(), [{ disconnect: ["github", "linear"] }]);
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches()[1], { connect: ["github", "linear"] });
});

test("none → account: a banner with no server named, then account", async () => {
  serve(NONE);
  const { find } = await mount(Region, props);
  await settle();
  await seg(find, 1);
  assert.match(find("[data-test=mode-banner]")!.textContent!, /plus rien n'est nommé/);
  await click(find("[data-test=mode-go]"));
  assert.deepEqual(patches(), [{ account: true }]);
});

test("352:C10 account → none: the dialog opens empty, validating it sends strict with connect [], and Annuler returns to the account", async () => {
  serve(NO_KEY);
  gateway.on("GET /api/agents/r/strict", () => ({ ...NO_KEY.strict, keeps: NO_KEY.strict.keeps.map((k) => ({ ...k, kept: false })) }));
  const { find, findAll } = await mount(Region, props);
  await settle();
  await seg(find, 3);
  assert.ok(find("[data-test=strict-dialog]"));
  assert.deepEqual(patches(), []);
  assert.equal(findAll("[data-test=strict-keep-row] input").filter((i) => (i as HTMLInputElement).checked).length, 0);
  assert.match(find("[data-test=strict-go]")!.textContent!, /Passer à aucun connecteur/);
  await click(find("[data-test=strict-go]"));
  assert.deepEqual(patches(), [{ connect: [], strict: true }]);
  assert.equal(find("[data-test=strict-dialog]"), null);
  assert.match(nuxt.toasts[0]!.title, /Ravel ne reçoit plus aucun connecteur/);
  await nuxt.toasts[0]!.actions![0]!.onClick!();
  assert.deepEqual(patches()[1], { account: true });
});

test("account → strict: the dialog opens with the servers called ticked, asking none", async () => {
  serve(NO_KEY);
  const { find, findAll } = await mount(Region, props);
  await settle();
  await seg(find, 2);
  assert.deepEqual(findAll("[data-test=strict-keep-row] input").map((i) => (i as HTMLInputElement).checked), [true, false]);
  assert.deepEqual(findAll("[data-test=strict-keep-row] input").map((i) => (i as HTMLInputElement).disabled), [false, false]);
  assert.deepEqual(patches(), []);
});

test("none → strict opens the Attacher list and sends nothing", async () => {
  serve(NONE);
  const { find } = await mount(Region, props);
  await settle();
  await seg(find, 2);
  await settle();
  assert.ok(document.querySelector("[data-test=attach-pop]"));
  assert.deepEqual(patches(), []);
});
