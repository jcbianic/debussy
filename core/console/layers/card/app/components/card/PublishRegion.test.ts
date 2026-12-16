// The region of the publication on the pull request (card 545), on the fake gateway: it reads the diff under `card-diff-<n>` (the key the Diff tab and the walkthrough read: one request serves all),
// draws a button for each repository whose pull request is open, publishes after the confirmation, reads the diff again, and tells a refusal of the domain in a toast.
import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import { CHANGES, SOURCE, detail } from "../../../test/fixtures.ts";
import PublishRegion from "./PublishRegion.vue";
import { useCardDiffRead } from "../../composables/useCardDiffRead.ts";

startEach(import.meta.url);

const PUBLISH = { artifact: 40, number: 128, title: "Bouton Publier", command: ["gh", "api", "{review}"], count: 2, blocked: "", lines: 0, body: 0, at: "" };
const serve = (publish: unknown = PUBLISH) => {
  gateway.on("GET /api/cards/7", () => detail({ card: { id: 7 } as never }));
  gateway.on("GET /api/cards/7/diff", () => ({ card: 7, branch: "card-7", files: CHANGES, sources: [{ ...SOURCE, pull: 128, pull_url: "https://github.com/acme/app/pull/128", artifact: 40, publish }], outdated: [] }));
};
/** The page's region read the diff under its key; the region under test only takes it. */
const mounted = async () => {
  const reader = await mountComposable(() => useCardDiffRead(() => "7"));
  await settle();
  const region = await mount(PublishRegion, { card: "7" });
  await settle();
  return { ...region, unmount: () => { region.unmount(); void reader.unmount(); } };
};
const confirm = async (find: (s: string) => Element | null) => {
  find("[data-popover]")!.dispatchEvent(new MouseEvent("mouseenter"));
  await nextTick();
  (find("[data-test=card-publish-go]") as HTMLButtonElement).click();
  await settle();
};

test("545:C11 it draws the button of the pull request read, with what is left to publish", async () => {
  serve();
  const { find, unmount } = await mounted();
  assert.equal(find("[data-test=card-publish-count]")!.textContent, "2");
  unmount();
});

test("545:C11 it draws nothing when no pull request is open on the repository", async () => {
  serve(null);
  const { find, unmount } = await mounted();
  assert.equal(find("[data-test=card-publish]"), null);
  unmount();
});

test("545:C11 the confirmation publishes on the route of the deposit, then the diff is read again", async () => {
  serve();
  gateway.on("POST /api/cards/7/pulls/40/publish", () => ({ card: 7, artifact: 40, number: 128, url: "u", outcome: "published", code: 0, lines: 2, body: 0, tail: "", seconds: 1 }));
  const { find, unmount } = await mounted();
  await confirm(find);
  assert.equal(gateway.to("POST /api/cards/7/pulls/40/publish").length, 1);
  assert.deepEqual(nuxt.refreshed.at(-1), ["card-diff-7"]);
  assert.equal(gateway.to("GET /api/cards/7/diff").length, 1, "it reads nothing itself");
  unmount();
});

test("545:C11 on a pull request chosen in the Diff tab it follows that read, and asks it again after the act", async () => {
  serve();
  gateway.on("POST /api/cards/7/pulls/40/publish", () => ({ card: 7, artifact: 40, number: 128, url: "u", outcome: "published", code: 0, lines: 2, body: 0, tail: "", seconds: 1 }));
  const reader = await mountComposable(() => useCardDiffRead(() => "7", () => 40));   // the default read is never made
  await settle();
  const region = await mount(PublishRegion, { card: "7", pull: 40 });
  await settle();
  assert.equal(region.find("[data-test=card-publish-count]")!.textContent, "2");
  await confirm(region.find);
  assert.deepEqual(nuxt.refreshed.at(-1), ["card-diff-7-40"]);
  region.unmount();
  void reader.unmount();
});

test("545:C11 a refusal of the domain shows its why in a toast", async () => {
  serve();
  gateway.on("POST /api/cards/7/pulls/40/publish", () => { throw gateway.failure(409, "Une publication sur #128 a commencé sans finir.", "PUBLISHING"); });
  const { find, unmount } = await mounted();
  await confirm(find);
  assert.match(nuxt.toasts.at(-1)?.title ?? "", /commencé sans finir/);
  unmount();
});

test("545:C11 a command that failed shows its code in a toast", async () => {
  serve();
  gateway.on("POST /api/cards/7/pulls/40/publish", () => ({ card: 7, artifact: 40, number: 128, url: "u", outcome: "failed", code: 1, lines: 0, body: 0, tail: "HTTP 422", seconds: 1 }));
  const { find, unmount } = await mounted();
  await confirm(find);
  assert.match(nuxt.toasts.at(-1)?.title ?? "", /code 1/);
  assert.match(nuxt.toasts.at(-1)?.description ?? "", /422/);
  unmount();
});
