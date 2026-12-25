// What was pressed or typed before the page was live is answered once it is, its components mounted (utils/early.ts).
export default defineNuxtPlugin((nuxtApp) => {
  nuxtApp.hooks.hookOnce("app:suspense:resolve", () => void nextTick(answerEarly));
});
