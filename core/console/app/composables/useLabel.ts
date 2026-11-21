// The one place that turns a key carried by data (`tk("…")`: a page's meta, a navigation entry, a table of enums) into its text
// (ADR 0080). The key is dynamic here and nowhere else: the lint's `no-dynamic-keys` makes this file its only exception.
import type { MessageKey } from "../utils/i18n";

export function useLabel() {
  const { t } = useI18n();
  return (key: MessageKey, params?: Record<string, unknown>) => (params ? t(key, params) : t(key));
}
