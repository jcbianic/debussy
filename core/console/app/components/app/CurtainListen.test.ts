import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import CurtainListen from "./CurtainListen.vue";

test("the listening line: Clair de lune on Spotify, in a new tab, with a quaver and a mention for a screen reader", async () => {
  const { find } = await mount(CurtainListen);
  const a = find("a[data-test=curtain-listen]") as HTMLAnchorElement;
  assert.equal(a.getAttribute("href"), "https://open.spotify.com/track/06FOI8vMw8ch8oNmWssBsi");
  assert.equal(a.getAttribute("target"), "_blank");
  assert.equal(a.getAttribute("rel"), "noopener noreferrer");
  assert.equal(a.querySelector("span")!.textContent, "Clair de lune — Debussy");
  assert.equal(a.querySelector(".curtain__hidden")!.textContent, " (Spotify, nouvel onglet)");
  assert.equal(a.querySelector("svg.curtain__note")!.getAttribute("aria-hidden"), "true");
  assert.equal(a.querySelector("svg path")!.getAttribute("d"), "M2 0.5h2M2 1.5h1M4 1.5h1M2 2.5h1M1 3.5h2M0 4.5h3M0 5.5h2");
});

test("a class given to it lands on the link, which is what places it in the door", async () => {
  const { find } = await mount(CurtainListen, { class: "curtain__listen--door" });
  assert.ok(find("a")!.classList.contains("curtain__listen--door"));
});
