// The panel of a lot's conversation beside the board (card 637) on the fake gateway: its head, its closing, and the region it holds.
import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, ref } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import LotTalkPanel from "./LotTalkPanel.vue";

startEach(import.meta.url);

const serve = (steward = "satie", lots = ["a", "b"].map((name) => ({ name, goal: "", state: "open", cards: 0 }))) => {
  let all = lots;
  for (const name of ["a", "b"]) gateway.on(`GET /api/boards/flux/lots/${name}/conversations`, { conversations: [], steward, steward_name: steward && "Satie" });
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots: all }, clones: [] }));
  gateway.on("PUT /api/boards/flux/lots", ({ body }: { body: { name: string; state: "open" | "landed" } }) => { all = all.map((l) => (l.name === body.name ? { ...l, state: body.state } : l)); return { board: "flux", lots: all }; });
};
const panel = async (more: Record<string, unknown> = {}) => {
  const open = ref(true);
  const lot = ref("a");
  const host = defineComponent({ render: () => h(LotTalkPanel, { open: open.value, "onUpdate:open": (v: boolean) => (open.value = v), board: "flux", name: lot.value, state: "open", docked: true, autofocus: true, ...more }) });
  const m = await mount(host);
  await settle();
  return { ...m, open, lot };
};
const area = (find: (s: string) => Element | null) => find("[data-test=lot-talk-composer]") as HTMLTextAreaElement;
const escape = (el: Element, prevented = false) => { const e = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }); if (prevented) e.preventDefault(); el.dispatchEvent(e); };

test("637 the head names the lot, says its state, leads to its page and closes; the field is asked to take the focus", async () => {
  serve();
  const { find, open } = await panel();
  assert.match(find("[data-test=lot-panel-head]")!.textContent!, /a.*ouvert/s);
  assert.equal(find("[data-test=lot-panel-page]")!.getAttribute("href"), "/boards/flux/lots/a");
  assert.equal(find("[data-test=board-talk-docked]")!.getAttribute("aria-label"), "Steward du lot a");
  assert.equal(area(find).hasAttribute("autofocus"), true);
  (find("[data-test=lot-panel-close]") as HTMLButtonElement).click();
  assert.equal(open.value, false);
});

test("637 Escape in the panel closes it, unless a list inside took it first", async () => {
  serve();
  const { find, open } = await panel();
  escape(area(find), true);
  assert.equal(open.value, true);
  escape(area(find));
  assert.equal(open.value, false);
});

test("637:C5 the text of an unsent message survives a walk through another lot", async () => {
  serve();
  const { find, lot } = await panel();
  area(find).value = "Où en es-tu ?";
  area(find).dispatchEvent(new Event("input"));
  await settle();
  lot.value = "b";
  await settle();
  assert.equal(area(find).value, "");
  lot.value = "a";
  await settle();
  assert.equal(area(find).value, "Où en es-tu ?");
});

test("637:C6 a landed lot has no field, and Reopen gives it back without leaving the panel", async () => {
  serve("satie", [{ name: "a", goal: "", state: "landed", cards: 0 }]);
  const { find } = await panel({ state: "landed" });
  assert.equal(area(find), null);
  assert.match(find("[data-test=lot-panel-head]")!.textContent!, /atterri/);
  (find("[data-test=lot-talk-reopen]") as HTMLButtonElement).click();
  await settle();
  assert.ok(area(find));
});

test("637:C7 with no post, the panel says how to declare one and leads to the configuration", async () => {
  serve("");
  const { find } = await panel();
  assert.match(find("[data-test=lot-talk-nopost]")!.textContent!, /\[lots\]/);
  assert.equal(find("[data-test=lot-talk-nopost] a")!.getAttribute("href"), "/instance/boards/flux");
});

// The focus starts where the Director left it, on the lot's button outside the panel; Escape is pressed where the focus then is.
const fromButton = async (more: Record<string, unknown>) => {
  const button = document.createElement("button");
  document.body.append(button);
  button.focus();
  const m = await panel(more);
  const inside = () => !!m.find("[data-test=lot-panel]")?.contains(document.activeElement);
  return { ...m, inside, done: () => button.remove() };
};

test("637 a lot with no field (landed, or no post) takes the focus on opening, so Escape closes it", async () => {
  for (const [steward, landed] of [["satie", true], ["", false]] as const) {
    serve(steward, [{ name: "a", goal: "", state: landed ? "landed" : "open", cards: 0 }]);
    const { open, inside, done, unmount } = await fromButton({ state: landed ? "landed" : "open" });
    assert.ok(inside(), `focus in the panel (steward « ${steward} », landed ${landed})`);
    escape(document.activeElement!);
    assert.equal(open.value, false);
    unmount();
    done();
  }
});

test("637 a step with the focus on a control of the conversation keeps the focus in the panel, so Escape still closes it", async () => {
  serve("satie", [{ name: "a", goal: "", state: "landed", cards: 0 }, { name: "b", goal: "", state: "open", cards: 0 }]);
  const { find, open, lot, inside, done } = await fromButton({ state: "landed", autofocus: false });
  (find("[data-test=lot-talk-reopen]") as HTMLButtonElement).focus();
  lot.value = "b";
  await settle();
  assert.ok(inside());
  escape(document.activeElement!);
  assert.equal(open.value, false);
  done();
});

test("637 Reopen, which removes the button that had the focus, leaves it in the panel", async () => {
  serve("satie", [{ name: "a", goal: "", state: "landed", cards: 0 }]);
  const state = ref<"open" | "landed">("landed");
  const open = ref(true);
  const host = defineComponent({ render: () => h(LotTalkPanel, { open: open.value, "onUpdate:open": (v: boolean) => (open.value = v), board: "flux", name: "a", state: state.value, docked: true }) });
  const { find } = await mount(host);
  await settle();
  const reopen = find("[data-test=lot-talk-reopen]") as HTMLButtonElement;
  reopen.focus();
  reopen.click();
  await settle();
  state.value = "open";   // the page's read of the board says so
  await settle();
  assert.ok(find("[data-test=lot-panel]")!.contains(document.activeElement));
  escape(document.activeElement!);
  assert.equal(open.value, false);
});

test("637 the field asks for the focus once: after it has had it, a field drawn again does not take it back", async () => {
  serve();
  const { find, lot } = await panel();
  area(find).focus();
  await settle();
  assert.equal(area(find).hasAttribute("autofocus"), false);
  lot.value = "b";   // another lot, clicked: it asks again
  await settle();
  assert.equal(area(find).hasAttribute("autofocus"), true);
});

test("647:C7 an abandoned lot's panel says « abandonné », never « atterri », and has no field", async () => {
  serve("satie", [{ name: "a", goal: "", state: "abandoned", cards: 0 }]);
  const { find } = await panel({ state: "abandoned" });
  assert.equal(area(find), null);
  assert.match(find("[data-test=lot-panel]")!.textContent!, /abandonné/);
  assert.doesNotMatch(find("[data-test=lot-panel]")!.textContent!, /atterri/);
});
