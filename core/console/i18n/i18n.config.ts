// vue-i18n's options for the console (ADR 0080). The messages come from the catalogues of the layers (i18n/locales/{fr,en}.json).
import { pluralRules } from "../app/utils/locale";

export default defineI18nConfig(() => ({
  legacy: false,
  fallbackLocale: false,
  pluralRules,
}));
