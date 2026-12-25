import { test } from "node:test";
import assert from "node:assert/strict";
import { createSSRApp, h, type Component } from "vue";
import { renderToString } from "vue/server-renderer";
import type { Router } from "vue-router";
import { mount } from "../../test/mount.ts";

const went: string[] = [];
const router = { currentRoute: { value: { path: "/" } }, resolve: (to: { path: string; query: Record<string, string> }) => ({ href: `${to.path}?${new URLSearchParams(to.query)}` }), push: async (to: string) => { went.push(to); }, options: { history: { base: "", createHref: (to: string) => to } } } as unknown as Router;
(globalThis as Record<string, unknown>).useRouter = () => router;
const { default: Ours } = await import("./UButton.ts");
const { default: NuxtUis } = await import("@nuxt/ui/components/Button.vue");

type Props = Record<string, unknown>;
const [icon, label] = ["i-lucide-x", "Voir"];
const WAYS: Props[] = [undefined, "primary", "secondary", "success", "info", "warning", "error", "neutral"].flatMap((color) =>
  [undefined, "solid", "outline", "soft", "subtle", "ghost", "link"].flatMap((variant) => [undefined, "xs", "sm", "md", "lg", "xl"].map((size) => ({ color, variant, size }))));
const SHAPES: Props[] = [
  {}, { label }, { icon }, { icon, label }, { slot: "3 cartes" }, { icon, slot: "3 cartes" }, { label, trailingIcon: icon }, { icon, trailingIcon: "i-lucide-check" }, { icon, label, trailing: true }, { icon, label, trailingIcon: "i-lucide-check", trailing: false },
  { label: "9", square: true }, { icon, label, block: true }, { label, disabled: true },
  { label, loading: true }, { icon, loading: true }, { icon, label, loading: true, trailing: true }, { label, trailingIcon: icon, loading: true }, { slot: "3 cartes", loading: true },
  { label, type: "submit", class: "act", title: "Voir la carte", autofocus: "", "aria-expanded": false, "data-test": "x", "data-slot": "close" },
  { label, to: "/cards/1?tab=diff#x" }, { icon, label, to: { path: "/cards/1", query: { tab: "diff" } } }, { label, to: "/cards/1", target: "_blank" }, { label, to: "/cards/1", disabled: true }, { label, to: "/cards/1", loading: true },
  { label, to: "https://example.org" }, { icon, label, href: "https://example.org/a?b=c", target: "_blank", rel: "noopener", class: "x" }, { label, href: "https://example.org", disabled: true },
];

/** What the server writes of a button: each element's attributes in one order, less the comments that bound the slots. */
async function drawn(Button: Component, { slot, ...props }: Props) {
  const html = await renderToString(createSSRApp({ render: () => h(Button, props, slot ? { default: () => slot } : {}) }));
  return html.replace(/<!--.*?-->/g, "").replace(/<(\w+)((?: [^\s=>]+(?:="[^"]*")?)+)>/g, (_, tag: string, said: string) => `<${tag}${said.match(/ [^\s=>]+(?:="[^"]*")?/g)!.sort().join("")}>`);
}

test("a button is drawn as Nuxt UI draws it, in every colour, variant and size, whatever it holds and wherever it leads", async () => {
  const some = [{}, { color: "neutral", variant: "ghost", size: "xs" }, { color: "error", variant: "outline", size: "lg" }];
  for (const asked of [...WAYS.map((way) => ({ ...way, icon, label })), ...SHAPES.flatMap((shape) => some.map((way) => ({ ...way, ...shape })))])
    assert.equal(await drawn(Ours as Component, asked), await drawn(NuxtUis, asked), JSON.stringify(asked));
});

/** Draws a button in the page and clicks it: what its own handler heard, and where the click led. */
async function clicked(props: Props, on: (e: Event) => void = () => {}) {
  went.length = 0;
  let heard = 0;
  const { find } = await mount(Ours as Component, { label, ...props, onClick: (e: Event) => { heard++; on(e); } });
  const click = new MouseEvent("click", { bubbles: true, cancelable: true });
  find("[data-slot=base]")!.firstElementChild!.dispatchEvent(click);
  return { heard, went: [...went], prevented: click.defaultPrevented };
}

test("a click is heard by the site first, then goes to the page, unless the site prevents it; off or loading, neither", async () => {
  assert.deepEqual(await clicked({}), { heard: 1, went: [], prevented: false });
  assert.deepEqual(await clicked({ to: "/cards/1" }), { heard: 1, went: ["/cards/1"], prevented: true });
  assert.deepEqual(await clicked({ to: "/cards/1" }, (e) => e.preventDefault()), { heard: 1, went: [], prevented: true });
  assert.deepEqual(await clicked({ href: "https://example.org" }), { heard: 1, went: [], prevented: false }, "the browser goes there");
  for (const off of [{ disabled: true }, { loading: true }]) assert.deepEqual(await clicked({ to: "/cards/1", ...off }), { heard: 0, went: [], prevented: true });
});
