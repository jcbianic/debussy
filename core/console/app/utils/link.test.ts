import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, nextTick, shallowRef } from "vue";
import type { RouteLocationRaw, Router } from "vue-router";
import { mount } from "../../test/mount.ts";
import { plainLink, pointed } from "./link.ts";

/* A router as the link asks of it: the console served under `base`, `/lost` no page of it. A page is one record for all its addresses, its last part a param of it. */
function routerAt(path: string, base = "") {
  const went: [string, string][] = [];
  const go = (how: string) => (to: string) => { went.push([how, to]); return Promise.reject(new Error("a navigation given up")); };
  const records = new Map<string, object>();
  const currentRoute = shallowRef({ path });
  const resolve = (to: RouteLocationRaw) => {
    const full = typeof to === "string" ? to : `${"path" in to && to.path ? to.path : currentRoute.value.path}${"query" in to && to.query ? `?${new URLSearchParams(to.query as Record<string, string>)}` : ""}${to.hash ?? ""}`;
    const [path] = full.split(/[?#]/) as [string], parts = decodeURI(path).split("/").filter(Boolean), kind = parts[0] ?? "";
    if (!records.has(kind)) records.set(kind, {});
    return { path, href: `${base}${full}`, matched: kind === "lost" ? [] : [records.get(kind)], params: { of: parts.slice(1) } };
  };
  const goTo = (address: string) => { currentRoute.value = resolve(address); };
  goTo(path);
  return { went, goTo, router: { currentRoute, resolve, push: go("push"), replace: go("replace"), options: { history: { base, createHref: (to: string) => base + to } } } as unknown as Router };
}

const Full = defineComponent({ name: "Full", inheritAttrs: false, props: { to: null, target: String }, setup: (p, { attrs, slots }) => () => h("b", { "data-full": String(p.to), "data-target": p.target, title: attrs.title }, slots.default?.({ href: "/given" })) });

/** Draws one link, with what a site writes on it. */
async function draw(router: Router, props: Record<string, unknown>, around: Record<string, unknown> = {}) {
  const Link = plainLink(Full, () => router);
  const page = await mount(defineComponent({ props: { link: { type: Object, required: true } }, setup: (p) => () => h("p", around, h(Link, p.link, { default: () => "Quai" })) }), { link: props });
  const a = () => page.find("a") as HTMLAnchorElement;
  const click = (o: MouseEventInit = {}) => { const e = new MouseEvent("click", { bubbles: true, cancelable: true, ...o }); a().dispatchEvent(e); return e.defaultPrevented; };
  return { ...page, a, click };
}

test("a link to a page is an `<a>` with its address under the console's base and what the site writes on it; a click goes there in its place", async () => {
  const { router, went } = routerAt("/", "/debussy");
  const { a, click, set } = await draw(router, { to: "/boards/b1?q=é#top", class: "board-link", title: "Voir", "data-test": "x" });
  assert.equal(a().outerHTML, `<a href="/debussy/boards/b1?q=é#top" class="board-link" title="Voir" data-test="x">Quai</a>`);
  assert.equal(click(), true, "the browser does not load it");
  await set({ link: { to: "/boards/b2", replace: "" } });
  click();
  assert.deepEqual(went, [["push", "/boards/b1?q=é#top"], ["replace", "/boards/b2"]]);
});

test("a location is told by the router, from the page shown, and again when another is", async () => {
  const { router, went, goTo } = routerAt("/cards/1");
  const { a, click } = await draw(router, { to: { query: { pull: "2" }, hash: "#plan" } });
  assert.equal(a().getAttribute("href"), "/cards/1?pull=2#plan");
  goTo("/cards/2");
  await nextTick();
  assert.equal(a().getAttribute("href"), "/cards/2?pull=2#plan");
  click();
  assert.deepEqual(went, [["push", "/cards/2?pull=2#plan"]]);
});

test("a click with a key or another button is the browser's; one prevented before it comes to the link goes nowhere", async () => {
  const { router, went } = routerAt("/");
  const { click } = await draw(router, { to: "/x" });
  for (const o of [{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { altKey: true }, { button: 1 }]) assert.equal(click(o), false);
  const held = await draw(router, { to: "/x" }, { onClickCapture: (e: Event) => e.preventDefault() });
  held.click();
  assert.deepEqual(went, []);
});

test("a site's own click comes after the link's: stopping or preventing it there keeps no one from the page", async () => {
  const { router, went } = routerAt("/");
  const heard: string[] = [];
  const { click } = await draw(router, { to: "/x", onClick: (e: Event) => { heard.push(`link, prevented: ${e.defaultPrevented}`); e.stopPropagation(); e.preventDefault(); } }, { onClick: () => heard.push("around") });
  click();
  assert.deepEqual([went, heard], [[["push", "/x"]], ["link, prevented: true"]]);
});

test("an address elsewhere, another tab, or a link Nuxt UI draws itself is Nuxt's own, with all it was given", async () => {
  const { router } = routerAt("/");
  for (const to of ["https://example.org", "//example.org", "/\\example.org", "/\t/example.org", "mailto:a@example.org", "#there", "", undefined])
    assert.equal((await draw(router, { to, title: "t" })).find("b")?.outerHTML, `<b data-full="${to}" title="t">Quai</b>`, String(to));
  assert.equal((await draw(router, { to: "/x", target: "_blank" })).find("b")?.getAttribute("data-target"), "_blank");
  assert.equal((await draw(router, { to: "/x", external: true })).find("b")?.getAttribute("data-full"), "/x");
  const custom = await mount(plainLink(Full, () => router), { to: "/x", custom: true }, { default: (({ href }: { href: string }) => href) as never });
  assert.equal(custom.find("b")?.textContent, "/given", "its slot is given what Nuxt's says");
});

test("a link says it is the current page only when asked, by its page alone, however the address shown is written, as soon as the router is there", async () => {
  const { router, goTo } = routerAt("/library/skills");
  assert.equal((await draw(router, { to: "/library/skills" })).a().getAttribute("aria-current"), null);
  const { a } = await draw(router, { to: "/library/skills?q=tri", ariaCurrentValue: "page" });
  assert.equal(a().getAttribute("aria-current"), "page");
  for (const [address, current] of [["/library/boards", null], ["/library/skills/?kind=x", "page"], ["/agents/skills", null], ["/library/skill%73#top", "page"], ["/library", null]] as const) {
    goTo(address);
    await nextTick();
    assert.equal(a().getAttribute("aria-current"), current, address);
  }
});

test("the reader comes to a link to a page: its address is told once until he leaves it, whatever he crosses in it; not one elsewhere, nor one that is no page", () => {
  const { router } = routerAt("/", "/debussy");
  const told: string[] = [];
  const hear = pointed(router, (to) => told.push(to));
  const at = document.createElement("div");
  at.innerHTML = `<a href="/debussy/cards/1?tab=diff"><i></i><b></b></a><p></p><a href="https://example.org/">2</a><a href="/debussy/lost">3</a><a>4</a>`;
  const [first, inner, other, ...rest] = ["a", "a i", "a b", "p", "a[href^=https]", "a[href$=lost]", "a:not([href])"].map((s) => at.querySelector(s)!);
  const come = (...targets: (Element | Document)[]) => { for (const target of targets) hear({ target } as unknown as Event); };
  come(first!, inner!, other!, document, ...rest);
  assert.deepEqual(told, ["/cards/1?tab=diff"]);
  come(inner!);
  assert.deepEqual(told, ["/cards/1?tab=diff", "/cards/1?tab=diff"], "come back to it, it is told again: what was fetched may be old");
});
