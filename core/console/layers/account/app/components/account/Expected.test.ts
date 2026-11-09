import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Expected from "./Expected.vue";

const NONE = { email: "", seen: "jean@example.org", seen_at: "2026-11-09T09:00:00Z", differs: false };
const props = { email: "jean@example.org", expected: NONE, busy: false, failure: "" };

test("none expected, it offers to expect this account", async () => {
  const { find, emitted } = await mount(Expected, props);
  assert.match(find("[data-test=account-expected]")!.textContent!, /n'attend aucun compte/);
  (find("[data-test=account-expect]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.expect, [["jean@example.org"]]);
});

test("this account expected, it offers to expect none", async () => {
  const { find, emitted } = await mount(Expected, { ...props, expected: { ...NONE, email: "jean@example.org" } });
  assert.match(find("[data-test=account-expected]")!.textContent!, /attend ce compte/);
  assert.equal(find("[data-test=account-expect]"), null);
  (find("[data-test=account-expect-none]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.expect, [[""]]);
});

test("another account expected, it warns and offers to expect this one instead", async () => {
  const other = { email: "jean@example.org", seen: "marie@example.org", seen_at: "2026-11-09T09:00:00Z", differs: true };
  const { find, emitted } = await mount(Expected, { ...props, email: "marie@example.org", expected: other });
  assert.match(find(".notice[data-tone=warn]")!.textContent!, /connecté à marie@example\.org, mais cette instance attend jean@example\.org/);
  const button = find("[data-test=account-expect]") as HTMLButtonElement;
  assert.match(button.textContent!, /Attendre marie@example\.org/);
  button.click();
  assert.deepEqual(emitted.expect, [["marie@example.org"]]);
});

test("a failure is said", async () => {
  const { find } = await mount(Expected, { ...props, failure: "EMAIL: refusé" });
  assert.match(find("[role=alert]")!.textContent!, /EMAIL: refusé/);
});
