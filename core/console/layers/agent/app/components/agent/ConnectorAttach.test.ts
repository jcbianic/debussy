import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { ConnectorEntry } from "../../utils/agentConnectors.ts";
import Attach from "./ConnectorAttach.vue";

const entry = (server: string, variables: ConnectorEntry["variables"] = []) => ({ fix: false, server, state: "connected", defined: true, uses: [], variables, ok: 0, ko: 0, session: "", session_name: "", n: 0, at: "", kind: "local", connectable: false }) as ConnectorEntry;

test("each candidate shows the variables it lacks, by name; ticked ones are attached together", async () => {
  const { find, findAll, emitted } = await mount(Attach, { candidates: [entry("github"), entry("sentry", [{ name: "SENTRY_TOKEN", present: false }, { name: "SENTRY_ORG", present: true }])] });
  const rows = findAll("[data-test=attach-server]");
  assert.match(rows[1]!.textContent!, /SENTRY_TOKEN absente/);
  assert.doesNotMatch(rows[1]!.textContent!, /SENTRY_ORG/);
  assert.equal((find("[data-test=attach-go]") as HTMLButtonElement).disabled, true);
  (rows[0]!.querySelector("input") as HTMLInputElement).click();
  (rows[1]!.querySelector("input") as HTMLInputElement).click();
  await new Promise((r) => setTimeout(r));
  (find("[data-test=attach-go]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.attach, [[["github", "sentry"]]]);
});

test("with nothing left to attach, it says so and offers no act", async () => {
  const { find } = await mount(Attach, { candidates: [] });
  assert.ok(find("[data-test=attach-none]"));
  assert.equal(find("[data-test=attach-go]"), null);
});

test("while the servers defined are not read it does not say that none is left", async () => {
  const { find } = await mount(Attach, { candidates: undefined });
  assert.equal(find("[data-test=attach-none]")!.textContent!.trim(), "…");
  assert.equal(!!find("[data-test=attach-go]"), false);
});

test("352:C10 each candidate carries the pastille of its kind", async () => {
  const { findAll } = await mount(Attach, { candidates: [{ ...entry("github"), kind: "local" }, { ...entry("notion"), kind: "remote" }] });
  assert.deepEqual(findAll("[data-test=attach-server] [data-test=connector-kind]").map((k) => k.textContent!.trim()), ["local", "distant"]);
});
