// Chaque réponse dit quelle release l'a produite : c'est ce qui permet de prouver la bascule.
export default defineEventHandler((event) => {
  setResponseHeader(event, "x-console-build", useRuntimeConfig(event).public.buildId);
});
