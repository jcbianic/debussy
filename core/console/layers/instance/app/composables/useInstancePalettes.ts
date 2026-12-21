import type { PaletteOffer } from "../utils/palettes";

export const useInstancePalettes = (onChange: () => Promise<unknown>, gateway = useGateway()) => useInstanceCopied<PaletteOffer>("palettes", onChange, gateway);
