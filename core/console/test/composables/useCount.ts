export function useCount(n: number) {
  const { t } = useI18n();
  return { text: computed(() => t("shell.ask.optional", n)) };
}
