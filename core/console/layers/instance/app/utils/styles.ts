import type { Schemas } from "~/utils/gateway.gen";
import type { LibraryFilter } from "../../../../app/utils/libraryFilter.ts";
import { paletteMatch, paletteTitle, palettesOrdered, palettesTally } from "./palettes.ts";

export type StyleOffer = Schemas["StyleView"];

export const stylesOrdered = (offers: readonly StyleOffer[]): StyleOffer[] => palettesOrdered(offers);

/** What a style says of itself: its name, else its word. */
export const styleTitle: (s: Pick<StyleOffer, "name" | "word">) => string = paletteTitle;

export const styleSettings = (s: Pick<StyleOffer, "base" | "values">): [string, string][] =>
  [["base", s.base], ...Object.keys(s.values).sort().map((k): [string, string] => [k, String(s.values[k])])];

export const stylesTally = (offers: readonly (Pick<StyleOffer, "source"> & Partial<Pick<StyleOffer, "word" | "name">>)[], q = ""): Tally => palettesTally(offers, q);

export const styleMatch: (s: Pick<StyleOffer, "source"> & Partial<Pick<StyleOffer, "word" | "name">>, filter: LibraryFilter) => boolean = paletteMatch;

/** The custom properties a style's sample is drawn with: the radius it sets (the panel's own, else the same); what it leaves to its base is left out. */
export const styleSample = (s: Pick<StyleOffer, "values">): Record<string, string> => {
  const radius = s.values.radius, panel = s.values["panel-radius"] ?? radius;
  return { ...(radius === undefined ? {} : { "--sk-sample-radius": `${radius}px` }), ...(panel === undefined ? {} : { "--sk-sample-panel-radius": `${panel}px` }) };
};
