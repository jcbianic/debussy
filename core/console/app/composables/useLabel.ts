// The one place that turns a key carried by data (`tk("…")`: a page's meta, a navigation entry, a table of enums) into its text
// (ADR 0080). The key is dynamic here and nowhere else: the lint's `no-dynamic-keys` makes this file its only exception.
import type { MessageKey } from "../utils/i18n";
import { speakFrenchWith, type Tongue } from "../utils/format";

export function useLabel() {
  const { t } = useI18n();
  return (key: MessageKey, params?: Record<string, unknown>) => (params ? t(key, params) : t(key));
}

/** Whether `key` is in the catalogues, in the reader's language (`te`). TRANSITION: an extension's command whose label is not a key (voice, probe) is shown as it is. */
export function useHasKey() {
  const { te } = useI18n();
  return (key: string) => te(key);
}

/** Lends the utils' French default (FRENCH, utils/format.ts) the console's French messages: called by the language plugin. */
export function provideFrench(i18n: { t: (key: MessageKey, params: Record<string, unknown>, options: { locale: string }) => string }) {
  speakFrenchWith((key, params) => i18n.t(key, params ?? {}, { locale: "fr" }));
}

/** The reader's language and how to say a message in it, for the pure utils that write text (they take it as a parameter, like `format.ts`). */
export function useTongue() {
  const { locale } = useI18n();
  const label = useLabel();
  const has = useHasKey();
  return computed<Tongue>(() => ({ language: locale.value === "en" ? "en" : "fr", t: label, label, has }));
}
