// `<USlideover>`, in place of Nuxt UI's: its rule is utils/overlay.ts.
import NuxtUiSlideover from "@nuxt/ui/components/Slideover.vue";
import { whenWanted } from "../utils/overlay.ts";

export default whenWanted(NuxtUiSlideover, "dialog");
