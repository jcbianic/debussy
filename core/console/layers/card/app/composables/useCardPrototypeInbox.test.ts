import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardPrototypeInbox } from "./useCardPrototypeInbox.ts";

startEach(import.meta.url);

const CHOICE = { type: "choice", artifact: 12, question: "tri", option: "a" };
// happy-dom loads no frame (its `contentWindow` is null): a frame is an element with a window of its own, as a browser gives each.
const frameOf = () => ({ contentWindow: {} }) as unknown as HTMLIFrameElement;
/** A message as a sandboxed frame sends it: from the origin "null", whichever frame it is. */
const say = (source: unknown, data: unknown, origin = "null") => window.dispatchEvent(new MessageEvent("message", { data, origin, source: source as MessageEventSource }));

test("a message of a registered frame becomes the proposal, and writes nothing; another window's, or another origin's, is not heard", async () => {
  const { result, unmount } = await mountComposable(() => useCardPrototypeInbox());
  const mine = frameOf(), stranger = frameOf();
  result.frame(mine, true);
  say(stranger.contentWindow, CHOICE);                   // a frame the page did not register
  say(window, CHOICE);                                   // the page itself, or any window
  say(mine.contentWindow, CHOICE, "http://localhost");   // a registered frame's window, but an origin a sandboxed frame has not
  say(null, CHOICE);
  await settle();
  assert.equal(result.proposal.value, null);
  say(mine.contentWindow, CHOICE);
  await settle();
  assert.deepEqual(result.proposal.value, CHOICE);
  await unmount();
});

test("the last message replaces the proposal, what is not a message leaves it as it is, and it can be dropped", async () => {
  const { result, unmount } = await mountComposable(() => useCardPrototypeInbox());
  const f = frameOf();
  result.frame(f, true);
  say(f.contentWindow, CHOICE);
  say(f.contentWindow, { type: "note", text: "Trop dense" });
  say(f.contentWindow, { ...CHOICE, artifact: "12" });
  say(f.contentWindow, "salut");
  await settle();
  assert.deepEqual(result.proposal.value, { type: "note", text: "Trop dense" });
  result.drop();
  assert.equal(result.proposal.value, null);
  await unmount();
});

test("a frame taken off the page is no longer heard, nor is a page that is gone", async () => {
  const { result, unmount } = await mountComposable(() => useCardPrototypeInbox());
  const f = frameOf();
  result.frame(f, true);
  result.frame(f, false);
  say(f.contentWindow, CHOICE);
  await settle();
  assert.equal(result.proposal.value, null);
  result.frame(f, true);
  await unmount();
  say(f.contentWindow, CHOICE);
  await settle();
  assert.equal(result.proposal.value, null);
});
