// What the build gives the files of Nuxt UI, which app/components/UButton.test.ts draws beside the console's: Nuxt (`#imports`) and the console's configuration (`#build/app.config`).
(globalThis as Record<string, unknown>).defineAppConfig = <T>(config: T) => config;
const { ui } = (await import("../app/app.config.ts")).default;
const config = { ui: { ...ui, icons: { loading: "i-lucide-loader-circle" } } };

export default config;
export { useNuxtApp, useRoute } from "./nuxt.ts";
export const useAppConfig = () => config;
export const onNuxtReady = () => {};
