import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { ConnectorEntry } from "../../utils/agentConnectors.ts";
import ConnectorRow from "./ConnectorRow.vue";

const entry = (more: Partial<ConnectorEntry>) =>
  ({ server: "figma", state: "connected", defined: true, uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", connectable: false, ...more }) as ConnectorEntry;
const now = Date.parse("2026-11-26T10:14:00Z");

test("the state is an icon and a word, and a missing variable says absente", async () => {
  const { find } = await mount(ConnectorRow, { entry: entry({ state: "failed", variables: [{ name: "TOKEN", present: false }, { name: "ORG", present: true }] }), now });
  assert.match(find("[data-test=connector-state]")!.textContent!, /en échec/);
  assert.ok(find("[data-test=connector-state] [data-icon]"));
  const vars = [...document.querySelectorAll("[data-test=connector-variable]")].map((v) => v.textContent!.trim());
  assert.deepEqual(vars, ["TOKEN absente", "ORG"]);
});

test("a server mcp.toml does not define has no variable, no command and no act", async () => {
  const { find, findAll } = await mount(ConnectorRow, { entry: entry({ state: "undefined", defined: false }), now });
  assert.match(find("[data-test=connector-undefined]")!.textContent!, /absent de mcp\.toml/);
  assert.equal(findAll("button, [data-test=connector-variables]").length, 0);
});

test("the name is a link to the server's page", async () => {
  const { find } = await mount(ConnectorRow, { entry: entry({ server: "github" }), now });
  assert.equal(find("[data-test=connector-name]")!.getAttribute("href"), "/library/connectors/github");
});

test("352:C5 a defined server carries the pastille of its kind, a server no file defines none", async () => {
  const local = await mount(ConnectorRow, { entry: entry({ kind: "local" }), now });
  assert.match(local.find("[data-test=connector-kind]")!.textContent!, /local/);
  const remote = await mount(ConnectorRow, { entry: entry({ kind: "remote" }), now });
  assert.match(remote.find("[data-test=connector-kind]")!.textContent!, /distant/);
  const none = await mount(ConnectorRow, { entry: entry({ state: "undefined", defined: false, kind: "" }), now });
  assert.equal(none.find("[data-test=connector-kind]"), null);
});

test("352:C5 a local server that fails says its fix lives in .env.local", async () => {
  const { find } = await mount(ConnectorRow, { entry: entry({ state: "failed", kind: "local" }), now });
  assert.match(find("[data-test=connector-why]")!.textContent!, /\.env\.local/);
  const ok = await mount(ConnectorRow, { entry: entry({ state: "failed", kind: "remote" }), now });
  assert.equal(ok.find("[data-test=connector-why]"), null);
});

const use = (status: string) => ({ agent: "r", agent_name: "Ravel", mode: "strict", state: "failed", status, ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "" });

test("352:C7 « Se connecter » appears for a remote server that needs auth, and says so when pressed", async () => {
  const { find, emitted } = await mount(ConnectorRow, { entry: entry({ state: "failed", kind: "remote", connectable: true, uses: [use("needs-auth")] }), now });
  assert.match(find("[data-test=connector-connect]")!.textContent!, /Se connecter/);
  (find("[data-test=connector-connect]") as HTMLElement).click();
  assert.equal(emitted.connect?.length, 1);
});

test("352:C7 no « Se connecter » for a server the domain does not say connectable (local, another status, connected)", async () => {
  for (const e of [entry({ kind: "local", state: "failed", uses: [use("needs-auth")] }), entry({ kind: "remote", state: "failed", uses: [use("")] }), entry({ kind: "remote", state: "connected", uses: [] })]) {
    const { find, unmount } = await mount(ConnectorRow, { entry: e, now });
    assert.equal(find("[data-test=connector-connect]"), null);
    unmount();
  }
});

test("352:C7 the slot connect is drawn under the row only while it is open", async () => {
  const slots = { connect: () => h("i", { "data-test": "region" }) };
  const closed = await mount(ConnectorRow, { entry: entry({}), now, connecting: false }, slots);
  assert.equal(closed.find("[data-test=region]"), null);
  const open = await mount(ConnectorRow, { entry: entry({}), now, connecting: true }, slots);
  assert.ok(open.find("[data-test=region]"));
});
