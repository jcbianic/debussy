import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { settle, startEach } from "../../../../../test/composable.ts";
import type { ConnectorEntry } from "../../utils/agentConnectors.ts";
import Add from "./ConnectorAddToAgent.vue";

startEach(import.meta.url);

const entry = (more: Partial<ConnectorEntry> = {}) => ({ server: "github", state: "connected", defined: true, uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more }) as ConnectorEntry;
const a = (id: string, mcp: string[] | null, mcp_mode = mcp == null ? "account" : "strict") => ({ id, shown: id.toUpperCase(), declared_by: ["instance"], mcp, mcp_mode });
const listing = { agents: [a("r", ["github"]), a("s", ["linear"]), a("c", null), a("v", null, "unread")] } as never;
const open = async (m: Awaited<ReturnType<typeof mount>>) => { (m.find("[data-test=add-trigger]") as HTMLElement).click(); await settle(); };

test("the ticked boxes are the agents that name the server, each with its mode; Vibe is disabled with its reason", async () => {
  const m = await mount(Add, { entry: entry(), listing });
  await open(m);
  const rows = m.findAll("[data-test=add-agent]");
  assert.deepEqual(rows.map((r) => (r.querySelector("input") as HTMLInputElement).checked), [true, false, false, false]);
  assert.match(rows[0]!.textContent!, /strict/);
  assert.match(rows[2]!.textContent!, /compte/);
  assert.equal((rows[3]!.querySelector("input") as HTMLInputElement).disabled, true);
  assert.match(rows[3]!.querySelector("[data-test=add-unread]")!.textContent!, /ignore/i);
  assert.equal((rows[1]!.querySelector("input") as HTMLInputElement).disabled, false);
});

test("ticking emits attach with the agent, unticking emits detach", async () => {
  const m = await mount(Add, { entry: entry(), listing });
  await open(m);
  const rows = m.findAll("[data-test=add-agent]");
  (rows[1]!.querySelector("input") as HTMLInputElement).click();
  (rows[0]!.querySelector("input") as HTMLInputElement).click();
  await settle();
  assert.deepEqual(m.emitted.attach, [["s"]]);
  assert.deepEqual(m.emitted.detach, [["r"]]);
});

test("a server no file defines has no popover", async () => {
  const m = await mount(Add, { entry: entry({ defined: false }), listing });
  assert.equal(m.find("[data-test=add-trigger]"), null);
});

test("with no agent that has a file it says so, but not of agents that are not read yet", async () => {
  for (const [listing, said] of [[{ agents: [] }, "Aucun agent n'a de fichier dans l'instance."], [undefined, "…"]] as const) {
    const m = await mount(Add, { entry: entry(), listing } as never);
    await open(m);
    assert.equal(m.find("[data-test=add-none]")!.textContent!.trim(), said);
  }
});
