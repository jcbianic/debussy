// Nuxt UI's semantic colours point at the active palette's tokens (see assets/css/theme/). A button with a face (solid, outline, soft,
// subtle; not ghost, not link) is a key, which a style may draw as one (components/base.css, .key).
import type { ExtensionCommandSpec } from "./utils/keys";
import type { ExtensionNavSpec } from "./utils/nav";

// `extensionCommands`: the keyboard commands the console layers of extensions declare (ADR 0057, D11): their config merges into this list.
// `extensionNav`: the entry of the sidebar each declares, and the address of its settings: merged the same way (`extensionEntries`, app/utils/nav.ts).
export default defineAppConfig({
  extensionCommands: [] as ExtensionCommandSpec[],
  extensionNav: [] as ExtensionNavSpec[],
  ui: {
    colors: { primary: "skin", neutral: "skin-neutral", success: "skin-ok", warning: "skin-warn", error: "skin-bad", info: "skin-info" },
    button: { variants: { variant: { solid: "key", outline: "key", soft: "key", subtle: "key" } } },
  },
});
