// What index.ts makes of the sources, without Nuxt: the names of icons a text says, and the sheet that draws them.
export function iconsSaid(text, said = new Set()) {
  for (const [, set, name] of text.matchAll(/\bi-(lucide|debussy)-([a-z0-9]+(?:-[a-z0-9]+)*)/g)) said.add(`${set}:${name}`);
  return said;
}

const url = (body) => `url("data:image/svg+xml,${`<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'>${body.replaceAll('"', "'").replaceAll("currentColor", "black")}</svg>`.replace(/[%<>#{}\n]/g, (c) => encodeURIComponent(c))}")`;

/** One rule for them all, on their own class (an icon Nuxt UI draws has no mask here: it would be a solid square), then each one's mask. No specificity (`:where`), in the
 *  layer where Nuxt UI's stood: any rule of the console sizes or colours an icon. */
export function iconSheet(icons) {
  return `@layer base{:where(.iconify--sheet){display:inline-block;width:1em;height:1em;background-color:currentColor;-webkit-mask:var(--svg) no-repeat 0 0/100% 100%;mask:var(--svg) no-repeat 0 0/100% 100%}
${icons.map(({ name, body }) => `:where(.i-${name.replace(":", "\\:")}){--svg:${url(body)}}`).join("\n")}}
`;
}
