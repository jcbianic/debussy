/* The console's one voice for a toast (card 633): it alone knows `useToast`, the durations, colours and icons. */
const SHORT = 5_000;
const LONG = 10_000;
const FAILED = "i-lucide-circle-alert";

export const copyText = async (text: string, write: (t: string) => Promise<void> = (t) => navigator.clipboard.writeText(t)): Promise<boolean> => {
  try { await write(text); return true; } catch { return false; }
};

export function useNotify() {
  const toast = useToast();
  const { t } = useI18n();
  const slots = useState<Record<string, string | number>>("notify:slots", () => ({}));
  /* A toast takes the place of the one of its slot: a new one, not Nuxt UI's same id, which would keep the old timer. */
  const show = (body: Parameters<typeof toast.add>[0], slot?: string) => {
    if (slot && slots.value[slot] !== undefined) toast.remove(slots.value[slot]!);
    const { id } = toast.add(body);
    if (slot) slots.value[slot] = id!;
  };
  const said = (title: string, o: { why?: string; action?: { label: string; to?: string; onClick?: () => void }; slot?: string } = {}) =>
    show({ title, description: o.why, duration: o.action ? LONG : SHORT, actions: o.action ? [o.action] : undefined }, o.slot);
  /** Written, but not delivered. */
  const held = (title: string, why: string) => show({ title, description: why, color: "warning", icon: "i-lucide-triangle-alert", duration: LONG });
  /** Refused or failed: `title` says what, `why` the reason. */
  const failed = (title: string, why: string) => show({ title, description: why, color: "error", icon: FAILED, duration: LONG });
  const copy = async (text: string) => {
    const done = await copyText(text);
    show({
      title: done ? t("shell.notify.copied") : t("shell.notify.copyFailed"),
      description: text.length <= 120 && !text.includes("\n") ? text : undefined,
      ...(done ? {} : { color: "error" as const, icon: FAILED }),
      duration: SHORT,
    }, "copy");
  };
  return { said, held, failed, copy };
}
