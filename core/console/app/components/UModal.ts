// `<UModal>`, in place of Nuxt UI's: its rule is utils/overlay.ts.
import NuxtUiModal from "@nuxt/ui/components/Modal.vue";
import { whenWanted } from "../utils/overlay.ts";

export default whenWanted(NuxtUiModal, "dialog");
