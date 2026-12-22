// The messages come from the layers' catalogues (ADR 0082).
import { pluralRules } from "../app/utils/locale";

export default defineI18nConfig(() => ({
  legacy: false,
  fallbackLocale: false,
  pluralRules,
}));
