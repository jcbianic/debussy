// Nuxt UI's semantic colours point at the active skin's tokens (see assets/css/theme/).
export default defineAppConfig({
  ui: {
    colors: { primary: "skin", neutral: "skin-neutral", success: "skin-ok", warning: "skin-warn", error: "skin-bad", info: "skin-info" },
  },
});
