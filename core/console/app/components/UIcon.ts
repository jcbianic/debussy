// `<UIcon>`, in place of Nuxt UI's: its rule is utils/icon.ts.
import NuxtUiIcon from "@nuxt/ui/components/Icon.vue";
import { sharedIcon } from "../utils/icon.ts";

export default sharedIcon(NuxtUiIcon);
