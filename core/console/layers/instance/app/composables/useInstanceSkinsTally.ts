// What the layout reads for the view Skins of the Library (ADR 0093, D3 and D12): the palettes and the styles the sources offer, once on each arrival on a
// view of the Library (`onLibrary`). The tab wears their total, by the message key of its label; `refresh` reads both again.
import { copiedKey, palettesTally, type PaletteOffer } from "../utils/palettes";
import { stylesTally, type StyleOffer } from "../utils/styles";
import { tallyAdd } from "../../../../app/utils/libraryFilter";

export function useInstanceSkinsTally(onLibrary: () => boolean) {
  const gateway = useGateway();
  const palettes = useLibraryRead<PaletteOffer[]>(copiedKey("palettes"), () => gateway<PaletteOffer[]>("/api/palettes"), onLibrary);
  const styles = useLibraryRead<StyleOffer[]>(copiedKey("styles"), () => gateway<StyleOffer[]>("/api/styles"), onLibrary);
  const tallies = { [tk("instance.skins.kind")]: computed(() => (palettes.data.value && styles.data.value ? tallyAdd(palettesTally(palettes.data.value), stylesTally(styles.data.value)) : null)) };
  return { tallies, refresh: () => Promise.all([palettes.refresh(), styles.refresh()]).then(() => undefined) };
}
