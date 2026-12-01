// The one place that turns a key carried by data (`tk("…")`: a page's meta, a navigation entry, a table of enums) into its text
// (ADR 0082). The key is dynamic here and nowhere else: the lint's `no-dynamic-keys` makes this file its only exception.
import type { MessageKey } from "../utils/i18n";
import type { Tongue } from "../utils/format";

export function useLabel() {
  const { t } = useI18n();
  return (key: MessageKey, params?: Record<string, unknown>, count?: number) => (count !== undefined ? t(key, params ?? {}, count) : params ? t(key, params) : t(key));
}

/** The reader's language and how to say a message in it, for the pure utils that write text (they take it as a parameter, like `format.ts`). */
export function useTongue() {
  const { locale } = useI18n();
  const label = useLabel();
  return computed<Tongue>(() => ({ language: locale.value === "en" ? "en" : "fr", t: label, label }));
}
