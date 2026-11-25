import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ServerFull from "./ServerFull.vue";

const live = (card: number, title: string, type: string, until: string) => ({ card, title, type, label: type, state: "up", port: 5000 + card, started_at: "2026-11-25T10:00:00Z", until, why: "" });
const servers = [live(171, "Panier", "app", "2026-11-25T11:00:00Z"), live(176, "Docs", "docs", "2026-11-25T10:50:00Z")];
const NOW = Date.parse("2026-11-25T10:26:00Z");
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("the ceiling reached: the count, each server with its card's link and the time it has left", async () => {
  const { find, findAll } = await mount(ServerFull, { servers, now: NOW });
  assert.equal(find("[data-test=server-full]")!.getAttribute("data-tone"), "warn");
  assert.match(text(find("[data-test=server-full]"))!, /^2\/2 en cours/);
  const links = findAll("[data-test=server-full-card]");
  assert.deepEqual(links.map((a) => [text(a), a.getAttribute("href")]), [["#171 Panier", "/cards/171"], ["#176 Docs", "/cards/176"]]);
  assert.deepEqual(findAll("[data-test=server-full-left]").map(text), ["⏱ 34 min", "⏱ 24 min"]);
});

test("■ asks to stop the server of that card and that type, and nothing else", async () => {
  const { findAll, emitted } = await mount(ServerFull, { servers, now: NOW });
  (findAll("[data-test=server-full-stop]")[1] as HTMLElement).click();
  assert.deepEqual(emitted.stop, [[176, "docs"]]);
});

test("while an act goes the ■ wait", async () => {
  const { findAll } = await mount(ServerFull, { servers, now: NOW, busy: true });
  assert.ok(findAll("[data-test=server-full-stop]").every((b) => b.hasAttribute("disabled")));
});

test("■ is a filled square, not the outline of an icon that reads as an empty box", async () => {
  const { findAll } = await mount(ServerFull, { servers, now: NOW });
  assert.ok(findAll("[data-test=server-full-stop]").every((b) => b.querySelector(".srv__square") && !b.querySelector(".i-lucide-square")));
});
