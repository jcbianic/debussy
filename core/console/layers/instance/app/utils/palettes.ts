// What the Library shows of the palettes a source offers (ADR 0093, D3), without Vue or Nuxt: the gateway's shape (generated) and the order of
// the catalogue. The brick checks every colour and refuses the pull itself; the console only shows what a palette gives.
import type { Schemas } from "~/utils/gateway.gen";
import { libraryFits, tallyBy, type LibraryFilter, type Tally } from "../../../../app/utils/libraryFilter.ts";

export type PaletteOffer = Schemas["PaletteView"];

/** The colours a screen of trust shows of a palette, in each mode: the grounds, the ink and the accent (the others are in the file). */
const SCREEN_TOKENS = ["ground", "surface", "ink", "accent", "docked"] as const;

/** The line a screen of trust shows of a palette in a mode: `ground #eef1fa · surface …`. */
export const paletteColours = (p: Pick<PaletteOffer, "light" | "dark">, mode: "light" | "dark"): string => SCREEN_TOKENS.map((k) => `${k} ${p[mode][k] ?? ""}`).join(" · ");

/** The palettes to pull come before the pulled, each by its word. */
export const palettesOrdered = <O extends Pick<PaletteOffer, "state" | "word">>(offers: readonly O[]): O[] =>
  [...offers].sort((a, b) => Number(a.state === "pulled") - Number(b.state === "pulled") || a.word.localeCompare(b.word));

/** What a palette says of itself: its name, else its word. */
export const paletteTitle = (p: Pick<PaletteOffer, "name" | "word">): string => p.name || p.word;

/** What the Library reads a kind copied as data under (`palettes`, `styles`): one name, shared by the layout that reads it and the page that draws it. */
export const copiedKey = (folder: "palettes" | "styles"): string => `library-${folder}`;

/** Whether a palette offered shows under the filter: its source is the one chosen, and the term is in its word, its name or its source. */
export const paletteMatch = (o: Pick<PaletteOffer, "source"> & Partial<Pick<PaletteOffer, "word" | "name">>, filter: LibraryFilter): boolean => libraryFits(filter, o.source, o.word, o.name, o.source);

/** What the palettes of the view Skins hold, by source, of what answers the term `q`. */
export const palettesTally = (offers: readonly (Pick<PaletteOffer, "source"> & Partial<Pick<PaletteOffer, "word" | "name">>)[], q = ""): Tally => tallyBy(offers.filter((o) => paletteMatch(o, { source: "", q })), (o) => o.source);

/** The tokens a card's swatch shows of a palette in a mode: the ground it sits on, then the dots on it. */
export const SWATCH_TOKENS = ["ground", "ink", "accent", "ok", "warn"] as const;

/** The swatch of a palette in a mode: each token of `SWATCH_TOKENS` the palette gives, with its colour, the ground first. */
export const paletteSwatch = (p: Pick<PaletteOffer, "light" | "dark">, mode: "light" | "dark"): [string, string][] =>
  SWATCH_TOKENS.filter((k) => p[mode][k]).map((k): [string, string] => [k, p[mode][k]!]);
