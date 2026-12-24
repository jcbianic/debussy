import { palettesTally } from "../utils/palettes";
import { stylesTally } from "../utils/styles";
import { tallyAdd } from "../../../../app/utils/libraryFilter";

export function useInstanceSkinsTally(onLibrary: () => boolean, term: () => string = () => "") {
  const read = instanceReads();
  const palettes = useLibraryRead(read.palettes(), onLibrary);
  const styles = useLibraryRead(read.styles(), onLibrary);
  const tallies = { [tk("instance.skins.kind")]: computed(() => (palettes.data.value && styles.data.value ? tallyAdd(palettesTally(palettes.data.value, term()), stylesTally(styles.data.value, term())) : null)) };
  return { tallies, refresh: () => Promise.all([palettes.refresh(), styles.refresh()]).then(() => undefined) };
}
