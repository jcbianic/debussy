// A composable for test/i18n.test.ts: it asks `useI18n` for the text, as a console composable does.
export function useCount(n: number) {
  const { t } = useI18n();
  return { text: computed(() => t("shell.ask.optional", n)) };
}
