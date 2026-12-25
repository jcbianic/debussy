// What index.ts makes of the sources, without Nuxt: the names of icons a text says, and the sheet that draws them.
export function iconsSaid(text, said = new Set()) {
  for (const [, set, name] of text.matchAll(/\bi-(lucide|debussy)-([a-z0-9]+(?:-[a-z0-9]+)*)/g)) said.add(`${set}:${name}`);
  return said;
}

const LINE = ' fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"';   // what Lucide writes on every icon
const STEP = 48;   // two squares of 24 an icon, the second one empty: a box a little higher than wide shows its own alone, and one of 11.5px or 13.5px cuts it on whole pixels
const EACH = 25;
const mine = ({ name }) => `:where(.i-${name.replace(":", "\\:")})`;

/** The icons of one image, one under the other, and the place of each. */
function column(icons) {
  const high = STEP * icons.length;
  const drawn = icons.map(({ body }, i) => ({ line: body.includes(LINE), shape: body.replaceAll(LINE, "").replace(/^<\w+/, (tag) => `${tag} transform="translate(0 ${STEP * i})"`) }));
  const shapes = (line) => drawn.filter((d) => d.line === line).map((d) => d.shape).join("");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 ${high}"><g${LINE}>${shapes(true)}</g>${shapes(false)}</svg>`;
  const image = svg.replaceAll('"', "'").replaceAll("currentColor", "black").replace(/[%<>#{}\n]/g, (c) => encodeURIComponent(c));
  const places = icons.map((icon, i) => (i ? `${mine(icon)}{-webkit-mask-position:0 ${+((100 * STEP * i) / (high - 24)).toFixed(4)}%}\n` : ""));
  return `${icons.map(mine).join(",")}{-webkit-mask-image:url("data:image/svg+xml,${image}")}\n${places.join("")}`;
}

/** One rule for them all, on their own class (an icon Nuxt UI draws has no mask here: it would be a solid square), then an image for every twenty-five. An image is a document to
 *  the browser: one an icon, a page spends more on making them than on all else it styles; but an icon draws its whole image again each time it is painted, so one for them all
 *  costs as much. In the order given, so that those a page draws together come together. No specificity (`:where`), in the layer where Nuxt UI's stood: any rule of the console
 *  sizes or colours an icon. `-webkit-` alone, which every browser reads: with `mask` beside it, each image would be written twice. */
export function iconSheet(icons) {
  const images = Array.from({ length: Math.ceil(icons.length / EACH) }, (_, i) => column(icons.slice(EACH * i, EACH * (i + 1))));
  return `@layer base{:where(.iconify--sheet){display:inline-block;width:1em;height:1em;background-color:currentColor;-webkit-mask:no-repeat 0 0/100% auto}
${images.join("")}}
`;
}
