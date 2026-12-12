// The region of a card's links tab (ADR 0104 D3): the list of links with the « Fusionner » of its pull requests, on the fake gateway. It takes the links' states and the review from the page,
// acts itself (useCardMerge) and asks the page to read the states again once the act is done.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { PR } from "../../../test/fixtures.ts";
import type { CardMergeView } from "../../utils/cards.ts";
import LinksRegion from "./LinksRegion.vue";

startEach(import.meta.url);

const MERGE: CardMergeView = { artifact: 15, number: 12, title: "Le tableau, corrigé", base: "main", recipe: "fusion", label: "Fusion", command: ["gh", "pr", "merge", "12"], state: "ready", blocked: "", by: "", by_name: "", at: "", code: null, outcome: "", tail: "" };
const links = { 14: { id: 14, kind: "pull", state: "open", title: "", merge: null }, 15: { id: 15, kind: "pull", state: "open", title: "", merge: MERGE } };

test("the button of a link reaches the act: its confirmation merges the pull request of that deposit, then the page is asked to read the states again", async () => {
  gateway.on("POST /api/cards/42/pulls/15/merge", { card: 42, artifact: 15, number: 12, url: "u", outcome: "merged", code: 0, state: "merged", tail: "", seconds: 1, forge: "merged" });
  const { find, findAll, emitted, unmount } = await mount(LinksRegion, { card: "42", shelf: PR, links });
  assert.equal(findAll("[data-test=card-merge]").length, 1, "the button of the pull request that has a merge to offer, and of that one alone");
  (find("[data-test=card-merge-go]") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to("POST /api/cards/42/pulls/15/merge").length, 1);
  assert.deepEqual(emitted.merged, [[]]);
  unmount();
});
