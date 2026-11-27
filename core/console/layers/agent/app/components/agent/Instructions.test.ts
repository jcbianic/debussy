import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Instructions from "./Instructions.vue";

const props = { text: "Tu mènes.", editing: false, dirty: false, conflict: false, gap: [] as string[], commit: null as { state: string; hash: string; why: string } | null, asking: false };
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

const commit = (state: string, hash = "", why = "") => ({ ...props, commit: { state, hash, why } });

test("the commit is told as it stands: written, committing, committed with its hash, then nothing more to do", async () => {
  assert.match((await mount(Instructions, commit("written"))).find("[data-test=agent-instructions-written]")!.textContent!, /Écrit/);
  const going = await mount(Instructions, commit("committing"));
  assert.match(going.find("[data-test=agent-instructions-committing]")!.textContent!, /Commit en cours/);
  assert.equal(going.find("[data-test=agent-instructions-retry]"), null);
  const done = await mount(Instructions, commit("committed", "abc1234"));
  assert.match(done.find("[data-test=agent-instructions-committed]")!.textContent!, /Commité · abc1234/);
  assert.equal(done.find("[data-test=agent-instructions-retry]"), null);
  click(done, "agent-instructions-hash");
  assert.deepEqual(done.emitted.copy, [["abc1234"]]);
  assert.equal((await mount(Instructions, props)).find("[data-test=agent-instructions-commit]"), null);
});

test("a commit that failed says the file is written but not committed, with why, and offers to retry it", async () => {
  const m = await mount(Instructions, commit("failed", "", "Debussy est en pause"));
  const said = m.find("[data-test=agent-instructions-failed]")!.textContent!;
  assert.match(said, /Fichier écrit, pas encore commité/);
  assert.match(said, /en pause/);
  click(m, "agent-instructions-retry");
  assert.equal(m.emitted.retry?.length, 1);
});

test("the editor offers the commit's message, filled in by the page and free to change", async () => {
  const m = await mount(Instructions, { ...props, editing: true, draft: "x", dirty: true, message: "agent(lead) : instructions" });
  const field = m.find("[data-test=agent-instructions-message]") as HTMLInputElement;
  assert.equal(field.value, "agent(lead) : instructions");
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
