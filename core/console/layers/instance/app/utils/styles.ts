// What the Library shows of the styles a source offers (ADR 0093, D12), without Vue or Nuxt: the gateway's shape (generated). A style is data, a
// base of the console and typed values: the brick checks each value and refuses the pull itself; the console only shows what a style sets.
import type { Schemas } from "~/utils/gateway.gen";
import type { LibraryFilter } from "../../../../app/utils/libraryFilter.ts";
import { paletteMatch, paletteTitle, palettesOrdered, palettesTally } from "./palettes.ts";

export type StyleOffer = Schemas["StyleView"];

/** The styles to pull come before the pulled, each by its word (as the palettes). */
export const stylesOrdered = (offers: readonly StyleOffer[]): StyleOffer[] => palettesOrdered(offers);

/** What a style says of itself: its name, else its word. */
export const styleTitle: (s: Pick<StyleOffer, "name" | "word">) => string = paletteTitle;

/** What a style sets, as its screen of trust shows it: its base, then each value by key, as the file gives it. */
export const styleSettings = (s: Pick<StyleOffer, "base" | "values">): [string, string][] =>
  [["base", s.base], ...Object.keys(s.values).sort().map((k): [string, string] => [k, String(s.values[k])])];

/** What the styles of the view Skins hold, by source. */
export const stylesTally = (offers: readonly (Pick<StyleOffer, "source"> & Partial<Pick<StyleOffer, "word" | "name">>)[], q = ""): Tally => palettesTally(offers, q);

/** Whether a style offered shows under the filter (as a palette). */
export const styleMatch: (s: Pick<StyleOffer, "source"> & Partial<Pick<StyleOffer, "word" | "name">>, filter: LibraryFilter) => boolean = paletteMatch;

/** The custom properties a style's sample is drawn with: the radius it sets (the panel's own, else the same); what it leaves to its base is left out. */
export const styleSample = (s: Pick<StyleOffer, "values">): Record<string, string> => {
  const radius = s.values.radius, panel = s.values["panel-radius"] ?? radius;
  return { ...(radius === undefined ? {} : { "--sk-sample-radius": `${radius}px` }), ...(panel === undefined ? {} : { "--sk-sample-panel-radius": `${panel}px` }) };
};
