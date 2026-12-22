import type { Schemas } from "~/utils/gateway.gen";
import { libraryFits, tallyBy, type LibraryFilter, type Tally } from "../../../../app/utils/libraryFilter.ts";

export type PaletteOffer = Schemas["PaletteView"];

const SCREEN_TOKENS = ["ground", "surface", "ink", "accent", "docked"] as const;

export const paletteColours = (p: Pick<PaletteOffer, "light" | "dark">, mode: "light" | "dark"): string => SCREEN_TOKENS.map((k) => `${k} ${p[mode][k] ?? ""}`).join(" · ");

export const palettesOrdered = <O extends Pick<PaletteOffer, "state" | "word">>(offers: readonly O[]): O[] =>
  [...offers].sort((a, b) => Number(a.state === "pulled") - Number(b.state === "pulled") || a.word.localeCompare(b.word));

/** What a palette says of itself: its name, else its word. */
export const paletteTitle = (p: Pick<PaletteOffer, "name" | "word">): string => p.name || p.word;

export const copiedKey = (folder: "palettes" | "styles"): string => `library-${folder}`;

export const paletteMatch = (o: Pick<PaletteOffer, "source"> & Partial<Pick<PaletteOffer, "word" | "name">>, filter: LibraryFilter): boolean => libraryFits(filter, o.source, o.word, o.name, o.source);

export const palettesTally = (offers: readonly (Pick<PaletteOffer, "source"> & Partial<Pick<PaletteOffer, "word" | "name">>)[], q = ""): Tally => tallyBy(offers.filter((o) => paletteMatch(o, { source: "", q })), (o) => o.source);

export const SWATCH_TOKENS = ["ground", "ink", "accent", "ok", "warn"] as const;

export const paletteSwatch = (p: Pick<PaletteOffer, "light" | "dark">, mode: "light" | "dark"): [string, string][] =>
  SWATCH_TOKENS.filter((k) => p[mode][k]).map((k): [string, string] => [k, p[mode][k]!]);
