import type { StyleOffer } from "../utils/styles";

export const useInstanceStyles = (onChange: () => Promise<unknown>, gateway = useGateway()) => useInstanceCopied<StyleOffer>("styles", onChange, gateway);
