import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import PullPublish from "./PullPublish.vue";
import type { CardPublishView } from "../../utils/cards.ts";

const PUBLISH: CardPublishView = { artifact: 5, number: 128, title: "Bouton Publier", command: ["gh", "api", "--input", "{review}"], count: 3, blocked: "", lines: 0, body: 0, at: "" };
const button = (find: (s: string) => Element | null) => find("[data-test=card-publish]") as HTMLButtonElement;
const popover = (find: (s: string) => Element | null) => find("[data-popover]")!;
const ask = async (find: (s: string) => Element | null) => { popover(find).dispatchEvent(new MouseEvent("mouseenter")); await nextTick(); };

test("545:C11 the button says « Publier sur la PR » and the count of what was sent and not published; its tip says where", async () => {
  const { find, set } = await mount(PullPublish, { publish: PUBLISH });
  const b = button(find);
  assert.match(b.textContent!, /Publier sur la PR/);
  assert.equal(find("[data-test=card-publish-count]")!.textContent, "3");
  assert.equal(b.hasAttribute("aria-disabled"), false);
  assert.match(b.getAttribute("title")!, /3 commentaires.*#128/);
  await set({ publish: null });
  assert.equal(find("[data-test=card-publish]"), null);
});

test("545:C11 with nothing to publish the button is dimmed (aria-disabled, never disabled) and its tip says to send the review first", async () => {
  const { find } = await mount(PullPublish, { publish: { ...PUBLISH, count: 0 } });
  const b = button(find);
  assert.equal(b.getAttribute("aria-disabled"), "true");
  assert.equal(b.hasAttribute("disabled"), false);
  assert.match(b.getAttribute("title")!, /envoyez d'abord votre revue/);
  await ask(find);
  assert.equal(popover(find).hasAttribute("data-open"), false);
});

test("545:C11 without a recipe, or while a publication is unsettled, the button is dimmed and its tip says why", async () => {
  const a = await mount(PullPublish, { publish: { ...PUBLISH, blocked: "RECIPE" } });
  assert.equal(button(a.find).getAttribute("aria-disabled"), "true");
  assert.match(button(a.find).getAttribute("title")!, /recette `publish`/);
  const b = await mount(PullPublish, { publish: { ...PUBLISH, blocked: "PUBLISHING" } });
  assert.equal(button(b.find).getAttribute("aria-disabled"), "true");
  assert.match(button(b.find).getAttribute("title")!, /commencé sans finir/);
});

test("545:C11 the confirmation says #N · title, the number of comments and the command; « Publier sur #N » publishes and closes", async () => {
  const { find, emitted } = await mount(PullPublish, { publish: PUBLISH });
  await ask(find);
  assert.equal(popover(find).hasAttribute("data-open"), true);
  const pop = find("[data-test=card-publish-pop]")!;
  assert.match(pop.textContent!, /#128/);
  assert.match(pop.textContent!, /Bouton Publier/);
  assert.match(pop.textContent!, /3 commentaires/);
  assert.match(pop.querySelector("code")!.textContent!, /gh api --input \{review\}/);
  assert.equal(pop.querySelector("button")!.getAttribute("data-test"), "card-publish-go");
  (find("[data-test=card-publish-go]") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(emitted.publish, [[]]);
  assert.equal(popover(find).hasAttribute("data-open"), false);
  await ask(find);
  (find("[data-test=card-publish-cancel]") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(emitted.publish, [[]]);
});

test("545:C11 while it publishes the button says « Publication… » with a fixed icon and cannot be clicked a second time", async () => {
  const { find, emitted } = await mount(PullPublish, { publish: PUBLISH, publishing: true });
  const b = button(find);
  assert.match(b.textContent!, /Publication…/);
  assert.equal(b.getAttribute("aria-busy"), "true");
  assert.equal(b.getAttribute("aria-disabled"), "true");
  assert.equal(b.querySelector(".animate-spin"), null);
  await ask(find);
  assert.equal(popover(find).hasAttribute("data-open"), false);
  assert.equal(emitted.publish, undefined);
});

test("545:C11 after the publication the count is back to 0 and a link to the pull request says what went where", async () => {
  const done = { ...PUBLISH, count: 0, lines: 2, body: 1, at: "2026-12-16T10:00:00Z" };
  const { find } = await mount(PullPublish, { publish: done, url: "https://github.com/acme/app/pull/128" });
  assert.equal(find("[data-test=card-publish-count]")!.textContent, "0");
  assert.match(button(find).getAttribute("title")!, /Rien de neuf depuis la publication sur #128/);
  const pill = find("[data-test=card-publish-done]") as HTMLAnchorElement;
  assert.equal(pill.getAttribute("href"), "https://github.com/acme/app/pull/128");
  assert.match(pill.textContent!, /#128/);
  assert.match(pill.getAttribute("title")!, /2 sur leurs lignes, 1 dans le corps/);
});
