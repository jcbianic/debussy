// The Library's styles (ADR 0093, D12): a kind copied as data (useInstanceCopied), as the palettes.
import type { StyleOffer } from "../utils/styles";

export const useInstanceStyles = (onChange: () => Promise<unknown>, gateway = useGateway()) => useInstanceCopied<StyleOffer>("styles", onChange, gateway);
