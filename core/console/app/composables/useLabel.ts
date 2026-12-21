import type { MessageKey } from "../utils/i18n";
import type { Tongue } from "../utils/format";

export function useLabel() {
  const { t } = useI18n();
  return (key: MessageKey, params?: Record<string, unknown>, count?: number) => (count !== undefined ? t(key, params ?? {}, count) : params ? t(key, params) : t(key));
}

export function useTongue() {
  const { locale } = useI18n();
  const label = useLabel();
  return computed<Tongue>(() => ({ language: locale.value === "en" ? "en" : "fr", t: label, label }));
}
