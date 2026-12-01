import type { Say } from "../utils/usageFigures.ts";

/** The sentences the rows say, in the reader's language. Each key is read here, so that the catalogues see it used. A surface's two counts
 * each agree with their own number (a plural takes one), so the sentence is made of two. */
export function useUsageSay(): Say {
  const { t } = useI18n();
  return {
    visits: (n) => t("usage.visits", { n }, n),
    command: (total, key, palette) => t("usage.commandLabel", { total, key, palette }),
    surface: (sent, abandoned, pct) => t("usage.surfaceLabel", { sent: t("usage.sent", { n: sent }, sent), abandoned: t("usage.abandoned", { n: abandoned }, abandoned), pct }),
  };
}
