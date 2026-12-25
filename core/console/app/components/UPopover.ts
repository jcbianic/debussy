// `<UPopover>`, in place of Nuxt UI's: its rule is utils/overlay.ts.
import NuxtUiPopover from "@nuxt/ui/components/Popover.vue";
import { whenWanted } from "../utils/overlay.ts";

export default whenWanted(NuxtUiPopover, "popover");
