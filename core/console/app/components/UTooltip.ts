// `<UTooltip>`, in place of Nuxt UI's: its rule is utils/overlay.ts.
import NuxtUiTooltip from "@nuxt/ui/components/Tooltip.vue";
import { whenWanted } from "../utils/overlay.ts";

export default whenWanted(NuxtUiTooltip, "tooltip");
