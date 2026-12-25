// `<UDropdownMenu>`, in place of Nuxt UI's: its rule is utils/overlay.ts.
import NuxtUiDropdownMenu from "@nuxt/ui/components/DropdownMenu.vue";
import { whenWanted } from "../utils/overlay.ts";

export default whenWanted(NuxtUiDropdownMenu, "menu");
