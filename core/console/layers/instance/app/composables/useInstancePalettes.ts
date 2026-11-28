// The Library's palettes (ADR 0093, D3): a kind copied as data (useInstanceCopied).
import type { PaletteOffer } from "../utils/palettes";

export const useInstancePalettes = (onChange: () => Promise<unknown>, gateway = useGateway()) => useInstanceCopied<PaletteOffer>("palettes", onChange, gateway);
