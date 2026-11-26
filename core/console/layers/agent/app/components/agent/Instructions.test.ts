import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Instructions from "./Instructions.vue";

const props = { text: "Tu mènes.", editing: false, dirty: false, conflict: false, gap: [] as string[], written: false, asking: false };
type Mounted = Awaited<ReturnType<typeof mount>>;
const click = (m: Mounted, test: string) => (m.find(`[data-test=${test}]`) as HTMLButtonElement).click();
const key = (m: Mounted, init: KeyboardEventInit) => m.find("[data-test=agent-instructions-draft]")!.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init }));

test("read, the instructions are drawn as Markdown, with the mention that a change takes effect at the next assignment; an agent with none says so", async () => {
  const m = await mount(Instructions, props);
  assert.match(m.find("[data-test=agent-instructions]")!.innerHTML, /Tu mènes\./);
  assert.match(m.find("[data-test=agent-instructions-effect]")!.textContent!, /prend effet à la prochaine affectation/i);
  click(m, "agent-instructions-edit");
  assert.deepEqual(m.emitted.edit, [[]]);
  const none = await mount(Instructions, { ...props, text: "" });
  assert.ok(none.find("[data-test=agent-instructions-none]"));
  assert.ok(none.find("[data-test=agent-instructions-effect]"));
});

test("a write is told « written, not committed »", async () => {
  const m = await mount(Instructions, { ...props, written: true });
  assert.match(m.find("[data-test=agent-instructions-written]")!.textContent!, /Écrit, pas commité/);
});

test("being edited, save stays greyed until the text changed, then sends; Cmd+Enter and Escape are the same acts", async () => {
  const still = await mount(Instructions, { ...props, editing: true, draft: "Tu mènes." });
  assert.equal((still.find("[data-test=agent-instructions-save]") as HTMLButtonElement).disabled, true);
  key(still, { key: "Enter", metaKey: true });
  assert.equal(still.emitted.save, undefined);
  key(still, { key: "Escape" });
  assert.equal(still.emitted.cancel?.length, 1);
  const changed = await mount(Instructions, { ...props, editing: true, draft: "Tu tranches.", dirty: true });
  assert.equal((changed.find("[data-test=agent-instructions-save]") as HTMLButtonElement).disabled, false);
  click(changed, "agent-instructions-save");
  key(changed, { key: "Enter", metaKey: true });
  assert.equal(changed.emitted.save?.length, 2);
  assert.ok(changed.find("[data-test=agent-instructions-effect]"));
  click(changed, "agent-instructions-cancel");
  assert.equal(changed.emitted.cancel?.length, 1);
});

test("asked to abandon, the editor says so and offers to abandon or to keep editing", async () => {
  const m = await mount(Instructions, { ...props, editing: true, draft: "x", dirty: true, asking: true });
  assert.match(m.find("[data-test=agent-instructions-abandon]")!.textContent!, /Abandonner les modifications ?/);
  click(m, "agent-instructions-abandon-yes");
  click(m, "agent-instructions-abandon-no");
  assert.deepEqual([m.emitted.abandon?.length, m.emitted.keep?.length], [1, 1]);
});

test("a conflict shows the gap, offers to see it and to restart from the new version, and has no overwrite button", async () => {
  const m = await mount(Instructions, { ...props, editing: true, draft: "Tu tranches.", dirty: true, conflict: true, gap: ["-Tu mènes.", "+Tu mènes bien."] });
  assert.match(m.find("[data-test=agent-instructions-conflict]")!.textContent!, /Le fichier a changé/);
  assert.equal(m.find("[data-test=agent-instructions-gap]"), null);
  click(m, "agent-instructions-see");
  await nextTick();
  assert.match(m.find("[data-test=agent-instructions-gap]")!.textContent!, /\+Tu mènes bien\./);
  click(m, "agent-instructions-restart");
  assert.equal(m.emitted.restart?.length, 1);
  assert.equal(m.find("[data-test=agent-instructions-overwrite]"), null);
  assert.ok(!/crase/.test(m.find("[data-test=agent-instructions-conflict]")!.textContent!));
});

test("a failed write says nothing was written, and the editor stays", async () => {
  const m = await mount(Instructions, { ...props, editing: true, draft: "x", dirty: true, error: "éditez-le à la main" });
  const e = m.find("[data-test=agent-instructions-error]")!.textContent!;
  assert.match(e, /Rien n'a été écrit/);
  assert.match(e, /éditez-le à la main/);
  assert.ok(m.find("[data-test=agent-instructions-draft]"));
});
