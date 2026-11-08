// Les couleurs sémantiques de Nuxt UI pointent sur les jetons du skin actif (voir skins.css).
export default defineAppConfig({
  ui: {
    colors: { primary: "skin", neutral: "skin-neutral", success: "skin-ok", warning: "skin-warn", error: "skin-bad", info: "skin-info" },
  },
});
