// What the Library shows of the palettes a source offers (ADR 0093, D3), without Vue or Nuxt: the gateway's shape (generated) and the order of
// the catalogue. The brick checks every colour and refuses the pull itself; the console only shows what a palette gives.
import type { Schemas } from "~/utils/gateway.gen";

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
