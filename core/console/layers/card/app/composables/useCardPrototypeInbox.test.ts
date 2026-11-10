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

test("a message of a registered frame is read and handled; another window's, or another origin's, is not", async () => {
  const heard: unknown[] = [];
  const { result, unmount } = await mountComposable(() => useCardPrototypeInbox(async (m) => { heard.push(m); }));
  const mine = frameOf(), stranger = frameOf();
  result.frame(mine, true);
  say(mine.contentWindow, CHOICE);
  say(stranger.contentWindow, CHOICE);              // a frame the page did not register
  say(window, CHOICE);                              // the page itself, or any window
  say(mine.contentWindow, CHOICE, "http://localhost");   // a registered frame's window, but an origin a sandboxed frame has not
  say(null, CHOICE);
  await settle();
  assert.deepEqual(heard, [CHOICE]);
  await unmount();
});

test("what is not a choice or a note is ignored, and a frame taken off the page is no longer heard", async () => {
  const heard: unknown[] = [];
  const { result, unmount } = await mountComposable(() => useCardPrototypeInbox(async (m) => { heard.push(m); }));
  const f = frameOf();
  result.frame(f, true);
  say(f.contentWindow, { type: "choice", artifact: "12", question: "tri", option: "a" });
  say(f.contentWindow, "salut");
  say(f.contentWindow, { type: "note", text: "Trop dense" });
  await settle();
  assert.deepEqual(heard, [{ type: "note", text: "Trop dense" }]);
  result.frame(f, false);
  say(f.contentWindow, CHOICE);
  await settle();
  assert.equal(heard.length, 1);
  await unmount();
});

test("one message is handled at a time: a frame that floods is heard once until it is done, and again after", async () => {
  let release!: () => void;
  let calls = 0;
  const { result, unmount } = await mountComposable(() => useCardPrototypeInbox(() => { calls++; return new Promise<void>((r) => { release = r; }); }));
  const f = frameOf();
  result.frame(f, true);
  for (let i = 0; i < 5; i++) say(f.contentWindow, CHOICE);
  await settle();
  assert.equal(calls, 1);
  release();
  await settle();
  say(f.contentWindow, CHOICE);
  await settle();
  assert.equal(calls, 2);
  release();
  await unmount();
});

test("a page that is gone hears nothing more", async () => {
  let calls = 0;
  const { result, unmount } = await mountComposable(() => useCardPrototypeInbox(async () => { calls++; }));
  const f = frameOf();
  result.frame(f, true);
  await unmount();
  say(f.contentWindow, CHOICE);
  await settle();
  assert.equal(calls, 0);
});
