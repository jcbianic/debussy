// The account's quota, shared under the key "account-quota" (Mistral Vibe's, `harness: "vibe"`, under "account-quota-vibe") (the header's card and the Compte page both read it, one timer): read
// again every minute (cheap: the ledger and a small file); `look` asks the probe to read it again when it is stale (at most once per
// 30 min, the gateway decides), as the console opens; `measure` has it read now; `reload` reads it again (after an act on the account).
import type { AccountPaceKind, AccountPaceMode, AccountTried } from "../utils/account";

// `relaunch(n)` is the Director's one click on a closed quota (ADR 0094): the probe is forced, and what it found is kept (`tried`: the quota
// answered, or is still closed; `n`: the cards in line when it was asked); `refusedAt` is when it found the quota still closed, "" otherwise.
// `queued` (the layout gives it) is how many cards wait in line for the quota, which the instance's attention says: when the quota reopens by itself (never by that
// click), a toast says it and how many cards resumed; `dismiss` forgets a result that was read.
export function useAccountQuota(o: { look?: boolean; queued?: Readonly<Ref<number>>; harness?: "claude" | "vibe" } = {}) {
  const api = useAccountApi();
  const harness = o.harness === "claude" ? "" : o.harness ?? "";   // Claude Code is the quota's default: its key and its calls say no harness
  const { data: quota, refresh } = usePolledRead(harness ? `account-quota-${harness}` : "account-quota", () => api.quota(harness).catch(() => null), { default: () => null, ms: 60_000 });
  if (o.look) onMounted(() => { api.probe(false, harness).then((q) => { quota.value = q; }).catch(() => {}); });

  const act = useAct();
  const measure = () => act.run(async () => { quota.value = await api.probe(true, harness); });
  const tried = ref<AccountTried | null>(null);
  const relaunch = (n = 0) => act.run(async () => {
    const q = await api.probe(true);
    quota.value = q;
    tried.value = { at: q.probed_at ?? new Date().toISOString(), ok: !q.closed, n };
  });
  const refusedAt = computed(() => (quota.value?.closed && tried.value && !tried.value.ok ? tried.value.at : ""));
  const dismiss = () => { if (tried.value?.ok) tried.value = null; };
  const toast = useToast();
  const { t } = useI18n();
  const { hour } = useFormat();
  let waiting = 0;   // the cards in line while the quota was closed: the last count, which the reopening zeroes
  const queued = o.queued;   // given by the layout alone: the page that tells the reopening, once
  if (queued) watch(() => quota.value?.closed ?? null, (now, was) => {
    if (now) waiting = queued.value;
    if (!now && was && !tried.value?.ok) toast.add({ title: t("account.hold.reopenedTitle", { at: hour(was.until || new Date().toISOString()) }), description: waiting > 0 ? t("account.hold.reopenedCards", { n: waiting }) : undefined, icon: "i-lucide-circle-check", color: "success" });
  });
  if (queued) watch(queued, (n) => { if (quota.value?.closed && n > 0) waiting = n; });
  const pace = (mode: AccountPaceMode, kind: AccountPaceKind) => act.run(async () => { quota.value = await api.pace(mode, kind); });
  return { quota, reload: refresh, measure, measuring: act.busy, measureFailure: act.failure, pace, relaunch, tried, refusedAt, dismiss };
}
