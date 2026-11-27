import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import AnswerReceipt from "./AnswerReceipt.vue";

const AT = Date.parse("2026-11-26T10:00:00Z");
const r = (o = {}) => ({ at: "2026-11-26T10:00:00Z", line: 5, to: 4, recipient: "s1", recipient_name: "Schubert", step: "sent", read_at: "", resumed_at: "", said: "", lost_at: "2026-11-26T10:05:00Z", until: "", ...o });
const props = (o = {}, now = AT) => ({ receipt: r(o), now });

test("three icons say the steps reached, the last one current", async () => {
  const { find, findAll } = await mount(AnswerReceipt, props({ step: "read", lost_at: "" }));
  assert.deepEqual(findAll("[data-step]").map((s) => `${s.getAttribute("data-step")}:${s.getAttribute("data-reached")}`), ["sent:true", "read:true", "resumed:false"]);
  assert.equal(find("[data-test=receipt]")!.getAttribute("data-k"), "read");
});

test("a lost answer says « Non reçue », who, and offers to tell again, which emits retell with the line", async () => {
  const { find, emitted } = await mount(AnswerReceipt, props({}, AT + 6 * 60_000));
  assert.equal(find("[data-test=receipt]")!.getAttribute("data-k"), "lost");
  assert.match(find("[data-test=receipt]")!.textContent!, /Non reçue/);
  assert.match(find("[data-test=receipt]")!.textContent!, /Schubert/);
  (find("[data-test=receipt-retell]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.retell, [[5]]);
});

test("a resumed answer says what the recipient said, and no retell is offered", async () => {
  const { find } = await mount(AnswerReceipt, props({ step: "resumed", said: "Je relance.", lost_at: "", until: "2026-11-26T10:20:00Z" }));
  assert.match(find("[data-test=receipt]")!.textContent!, /Je relance\./);
  assert.equal(find("[data-test=receipt-retell]"), null);
});

test("past `until`, a resumed receipt draws nothing", async () => {
  const { find } = await mount(AnswerReceipt, props({ step: "resumed", lost_at: "", until: "2026-11-26T10:20:00Z" }, AT + 21 * 60_000));
  assert.equal(find("[data-test=receipt]"), null);
});
