// Before the catalogue's route: its address carries its hash, so a browser keeps it a year (nuxt.config.ts, `httpCacheDuration`). The
// route of @nuxtjs/i18n answers any hash with this build's catalogue: asked at the address of another build (a tab opened before the
// console changed builds switches language), it would be kept a year there, and read for that build's if it serves again (a build set
// aside is reused, core/cli/debussy_cli/stack.py). Such an address is sent, unkept, to this build's.
declare const __I18N_LOCALE_HASHES__: Record<string, string>;   // written in the server's code by @nuxtjs/i18n at the build: each locale's hash

const CATALOGUE = /^\/_i18n\/([^/]+)\/([^/]+)\/messages\.json$/;

export default defineEventHandler((event) => {
  const [, hash, locale] = CATALOGUE.exec(event.path.split("?")[0]!) ?? [];
  const own = locale ? __I18N_LOCALE_HASHES__[locale] : undefined;
  if (!own || hash === own) return;
  setResponseHeader(event, "cache-control", "no-store");
  return sendRedirect(event, `/_i18n/${own}/${locale}/messages.json`, 307);
});
