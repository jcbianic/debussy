import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import AskPiece from "./AskPiece.vue";

type Mounted = Awaited<ReturnType<typeof mount>>;
const props = (more = {}) => ({ label: "Avant / Après", icon: "i-lucide-hand-helping", ...more });
const area = (m: Mounted) => m.find("textarea") as HTMLTextAreaElement;
const write = async (m: Mounted, text: string) => { area(m).value = text; area(m).dispatchEvent(new Event("input", { bubbles: true })); await m.set({}); };
/** The popover's trigger: the test stub opens on a pointer entering it, as the real one does on the hand's click. */
const click = async (m: Mounted) => { m.find("[data-popover]")!.dispatchEvent(new Event("mouseenter")); await m.set({}); };
const key = async (m: Mounted, k: string) => { area(m).dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true })); await m.set({}); };

test("536:C5 a click opens a one-line note; Enter emits it; Escape sends nothing", async () => {
  const m = await mount(AskPiece, props());
  const hand = m.find("[data-test=card-ask]") as HTMLButtonElement;
  assert.equal(hand.getAttribute("aria-label"), "Demander « Avant / Après »");
  assert.equal(hand.title, "Demander « Avant / Après »");
  assert.equal(m.find("[data-popover]")!.hasAttribute("data-open"), false, "closed until a click");
  await click(m);
  assert.equal(m.find("[data-popover]")!.hasAttribute("data-open"), true);
  await write(m, "  les deux écrans ");
  await key(m, "Enter");
  assert.deepEqual(m.emitted.ask, [["les deux écrans"]], "the note, trimmed");
  assert.equal(m.find("[data-popover]")!.hasAttribute("data-open"), false, "closed once sent");
  await click(m);
  assert.equal(area(m).value, "", "emptied for the next one");
  await write(m, "oubliée");
  await key(m, "Escape");
  assert.equal(m.emitted.ask!.length, 1, "Escape sends nothing");
  assert.equal(m.find("[data-popover]")!.hasAttribute("data-open"), false);
});

test("536 Enter sends an empty note too: the note is optional", async () => {
  const m = await mount(AskPiece, props());
  await click(m);
  await key(m, "Enter");
  assert.deepEqual(m.emitted.ask, [[""]]);
});

test("536 busy breathes; a refusal is written under it", async () => {
  const m = await mount(AskPiece, props({ busy: true }));
  assert.equal(m.find("[data-test=card-ask]")!.getAttribute("data-busy"), "true");
  assert.equal(m.find("[data-test=card-ask-failure]"), null);
  await m.set({ busy: false, failure: "Refusé : l'étape est finie." });
  assert.equal(m.find("[data-test=card-ask]")!.hasAttribute("data-busy"), false);
  assert.equal(m.find("[data-test=card-ask-failure]")!.textContent!.trim(), "Refusé : l'étape est finie.");
});
