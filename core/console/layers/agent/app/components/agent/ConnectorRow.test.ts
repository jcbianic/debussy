import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { ConnectorEntry } from "../../utils/agentConnectors.ts";
import ConnectorRow from "./ConnectorRow.vue";

const entry = (more: Partial<ConnectorEntry>) =>
  ({ server: "figma", state: "connected", defined: true, uses: [], variables: [], ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", ...more }) as ConnectorEntry;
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
