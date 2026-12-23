// `<UIcon>`, in place of Nuxt UI's: its rule is utils/icon.ts.
import NuxtUiIcon from "@nuxt/ui/components/Icon.vue";
import icons from "#build/icons.mjs";
import { plainIcon } from "../utils/icon.ts";

export default plainIcon(NuxtUiIcon, icons);
